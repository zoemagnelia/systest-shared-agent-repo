#!/usr/bin/env python3
"""psu-rate-watch - link-health monitor for lab PSU switch ports (early warning for b7yd).

Watches three switch-side proxies for the marginal-link / EA-supply fault, BEFORE a supply's
HV output dies and a test fails:
  (a) Modbus data-rate degradation - a port's Unicast Rx dropping to ~half its peers
      (PS4 ran ~9/s vs peers ~20/s on 2026-11-24);
  (b) negotiated speed/duplex falling off 100FDx - the remote twin of the bench symptom
      "green link LED on, ORANGE off" (supply linked but not at clean 100Mb);
  (c) FCS (CRC) error growth on the port - a marginal cable/connector accumulating errors.
Read-only: box->jump->switch, 'show interfaces <port>' + 'show interfaces brief' on the known
PSU ports. CHANGE-ONLY events + a --pending push feed. Switch password sourced from the jump's
.env, never printed.
"""
import json, os, re, subprocess, datetime, statistics, sys

STATE_DIR = os.path.expanduser('~/lab-team/state')
STATUS    = os.path.join(STATE_DIR, 'psu-rate-status.json')
STATE     = os.path.join(STATE_DIR, 'psu-rate-state.json')

LABS = {
    'scitl1': {'switch': '10.1.186.2', 'jump': 'joby@10.1.186.64', 'ports': ['1/3', '1/4', '1/5', '1/6']},
    'scitl2': {'switch': '10.1.187.2', 'jump': 'joby@10.1.187.64', 'ports': ['1/5', '1/6', '1/7', '1/8']},
    'critl':  {'switch': '10.29.96.3', 'jump': 'joby@10.29.96.64', 'ports': ['1/5', '1/6', '1/7', '1/8']},
}
# --- rate degradation: active-poll + absolute floor + below-peers ---
RATE_ABS_MAX      = 14    # pkts/s at/under = suspect (healthy ~20)
RATE_ACTIVE_FLOOR = 16    # peer median must be >= this to judge (lab actually commanding)
RATE_FRAC         = 0.6   # flag if port < 60% of peer median
PERSIST           = 2     # consecutive qualifying polls before alerting (~30 min @ */15)
# --- speed/duplex: PSUs run 100 Mb full-duplex; anything else = degraded link ("orange off") ---
EXPECTED_MODE     = '100FDx'
# --- FCS errors: flag when a port gains this many CRC errors within one poll interval ---
FCS_DELTA_MAX     = 25

SSH_KEX = ('-o KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1 '
           '-o HostKeyAlgorithms=+ssh-rsa,ssh-dss -o PubkeyAcceptedAlgorithms=+ssh-rsa '
           '-o Ciphers=+aes128-cbc,3des-cbc -o MACs=+hmac-sha1')

SNIPPET = r'''set +e
echo "### SWITCH"
set -a; source ~/Documents/lab-automation/.env 2>/dev/null; set +a
export SSHPASS="${SWITCH_PASS_SWNET01:-$SWITCH_PASS}"
SSHOPTS="-tt -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 __KEX__"
{
  sleep 3; printf ' no page\r'
__PORTCMDS__
  sleep 6; printf ' show interfaces brief\r'
  sleep 6; printf ' exit\r'
  sleep 2
} | sshpass -e ssh $SSHOPTS manager@__SWITCH__ 2>&1 | sed -r "s/\x1B\[[0-9;?]*[a-zA-Z]//g; s/\x1B[=>()][A-Za-z0-9]?//g" | tr -d '\r'
'''


def now_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _to_utc(ts):
    d = datetime.datetime.fromisoformat(ts)
    if d.tzinfo is None:
        d = d.astimezone()
    return d.astimezone(datetime.timezone.utc)


def parse_ports(text):
    """port -> {rx, fcs, link} from the 'show interfaces <port>' detail sections."""
    out = {}
    parts = re.split(r'Port Counters for port\s+(\S+)', text)
    for i in range(1, len(parts) - 1, 2):
        port = parts[i].strip()
        body = parts[i + 1]
        d = {}
        m = re.search(r'Unicast Rx \(Pkts/sec\)\s*:\s*([\d,]+)', body)
        if m:
            d['rx'] = int(m.group(1).replace(',', ''))
        m = re.search(r'FCS Rx\s*:\s*([\d,]+)', body)
        if m:
            d['fcs'] = int(m.group(1).replace(',', ''))
        m = re.search(r'Link Status\s*:\s*(\S+)', body)
        if m:
            d['link'] = m.group(1)
        out[port] = d
    return out


def parse_modes(text):
    """port -> negotiated mode (e.g. 100FDx) from 'show interfaces brief'."""
    modes = {}
    for ln in text.splitlines():
        mp = re.match(r'\s*(\d+/\d+)\s', ln)
        if not mp:
            continue
        ms = re.search(r'\b(\d+(?:FDx|HDx))\b', ln)
        if ms:
            modes[mp.group(1)] = ms.group(1)
    return modes


def evaluate(lab, ports, pdata, modes, lst, events):
    """Update per-port state for rate / speed / FCS; append change-only events."""
    present = {p: pdata[p]['rx'] for p in ports if p in pdata and 'rx' in pdata[p]}
    out = {}
    for p in ports:
        d = pdata.get(p, {})
        rx, fcs = d.get('rx'), d.get('fcs')
        mode = modes.get(p)
        pst = lst.setdefault(p, {})
        for _k, _dv in (('rx', None), ('degr_count', 0), ('degraded', False),
                        ('speed_bad', False), ('fcs', None), ('fcs_climbing', False)):
            pst.setdefault(_k, _dv)   # backfill so older/partial state never KeyErrors
        # (a) Modbus rate degradation
        if rx is not None:
            peers = [v for q, v in present.items() if q != p]
            med = statistics.median(peers) if peers else 0
            is_low = med >= RATE_ACTIVE_FLOOR and rx <= RATE_ABS_MAX and rx < RATE_FRAC * med
            pst['degr_count'] = pst['degr_count'] + 1 if is_low else 0
            if pst['degr_count'] >= PERSIST and not pst['degraded']:
                pst['degraded'] = True
                events.append({'ts': now_iso(), 'lab': lab, 'port': p, 'event': 'rate-degraded',
                               'rx_pps': rx, 'peer_median': med})
            elif pst['degraded'] and not is_low:
                pst['degraded'] = False
                pst['degr_count'] = 0
                events.append({'ts': now_iso(), 'lab': lab, 'port': p, 'event': 'rate-recovered',
                               'rx_pps': rx, 'peer_median': med})
            pst['rx'] = rx
        # (b) speed/duplex off 100FDx  (remote proxy for "orange LED off")
        if mode:
            bad = (mode != EXPECTED_MODE)
            if bad and not pst['speed_bad']:
                pst['speed_bad'] = True
                events.append({'ts': now_iso(), 'lab': lab, 'port': p, 'event': 'speed-degraded', 'mode': mode})
            elif not bad and pst['speed_bad']:
                pst['speed_bad'] = False
                events.append({'ts': now_iso(), 'lab': lab, 'port': p, 'event': 'speed-restored', 'mode': mode})
        # (c) FCS error growth
        if fcs is not None:
            last = pst.get('fcs')
            if last is not None and fcs >= last:
                delta = fcs - last
                if delta >= FCS_DELTA_MAX and not pst['fcs_climbing']:
                    pst['fcs_climbing'] = True
                    events.append({'ts': now_iso(), 'lab': lab, 'port': p, 'event': 'fcs-climbing',
                                   'delta': delta, 'fcs': fcs})
                elif delta < FCS_DELTA_MAX and pst['fcs_climbing']:
                    pst['fcs_climbing'] = False
                    events.append({'ts': now_iso(), 'lab': lab, 'port': p, 'event': 'fcs-settled', 'fcs': fcs})
            elif last is not None and fcs < last:
                pst['fcs_climbing'] = False      # counter cleared/reboot -> reset baseline
            pst['fcs'] = fcs
        out[p] = {'rx': rx, 'mode': mode, 'fcs': fcs, 'degraded': pst['degraded'],
                  'speed_bad': pst['speed_bad'], 'fcs_climbing': pst['fcs_climbing']}
    return out


EVTYPES = ('rate-degraded', 'rate-recovered', 'speed-degraded', 'speed-restored',
           'fcs-climbing', 'fcs-settled')


def _fmt(e):
    ev = e['event']
    if ev == 'rate-degraded':
        return '%s %s Modbus DEGRADED %s/s (peers ~%s)' % (e['lab'], e['port'], e['rx_pps'], int(e['peer_median']))
    if ev == 'rate-recovered':
        return '%s %s Modbus recovered (%s/s)' % (e['lab'], e['port'], e['rx_pps'])
    if ev == 'speed-degraded':
        return '%s %s link %s (expected %s) [orange-off]' % (e['lab'], e['port'], e.get('mode'), EXPECTED_MODE)
    if ev == 'speed-restored':
        return '%s %s link back to %s' % (e['lab'], e['port'], e.get('mode'))
    if ev == 'fcs-climbing':
        return '%s %s FCS errors climbing (+%s/interval)' % (e['lab'], e['port'], e.get('delta'))
    if ev == 'fcs-settled':
        return '%s %s FCS errors settled' % (e['lab'], e['port'])
    return '%s %s %s' % (e['lab'], e['port'], ev)


def cmd_pending(window_hours=6):
    state = load_json(STATE, {})
    now = datetime.datetime.now(datetime.timezone.utc)
    floor = now - datetime.timedelta(hours=window_hours)
    thr = state.get('notified_through')
    if thr:
        try:
            floor = max(floor, _to_utc(thr))
        except Exception:
            pass
    months = sorted({now.strftime('%Y-%m'), (now - datetime.timedelta(days=2)).strftime('%Y-%m')})
    evs = []
    for mo in months:
        p = os.path.join(STATE_DIR, 'psu-rate-%s.ndjson' % mo)
        if not os.path.exists(p):
            continue
        for ln in open(p):
            try:
                e = json.loads(ln)
                if e.get('event') not in EVTYPES:
                    continue
                dd = _to_utc(e['ts'])
            except Exception:
                continue
            if dd > floor:
                evs.append((dd, e))
    if not evs:
        return
    newest = max(dd for dd, _ in evs)
    parts = [_fmt(e) for _, e in sorted(evs)]
    state['notified_through'] = newest.isoformat()
    with open(STATE, 'w') as f:
        json.dump(state, f, indent=2)
    print(('PSU: ' + ' | '.join(parts))[:290])


def main():
    os.makedirs(STATE_DIR, exist_ok=True)
    state = load_json(STATE, {})
    status = {'generated': now_iso(), 'labs': {}}
    events = []
    month = datetime.date.today().strftime('%Y-%m')
    events_path = os.path.join(STATE_DIR, 'psu-rate-%s.ndjson' % month)
    for lab, cfg in LABS.items():
        lst = state.setdefault(lab, {})
        txt = run_lab(cfg)
        if txt is None:
            status['labs'][lab] = {'ok': False, 'error': 'poll-failed'}
            continue
        out = evaluate(lab, cfg['ports'], parse_ports(txt), parse_modes(txt), lst, events)
        peers = [v['rx'] for v in out.values() if v['rx'] is not None]
        status['labs'][lab] = {'ok': True,
                               'peer_median': statistics.median(peers) if peers else None,
                               'ports': out}
    if events:
        with open(events_path, 'a') as f:
            for e in events:
                f.write(json.dumps(e) + '\n')
    with open(STATUS, 'w') as f:
        json.dump(status, f, indent=2)
    with open(STATE, 'w') as f:
        json.dump(state, f, indent=2)
    print('[%s] rate-poll %d labs; %d event(s)%s' %
          (now_iso(), len(LABS), len(events), ' -> ' + events_path if events else ''))
    for lab in LABS:
        li = status['labs'].get(lab, {})
        if li.get('ok'):
            def tag(d):
                t = []
                if d['degraded']:
                    t.append('RATE')
                if d['speed_bad']:
                    t.append('SPEED')
                if d['fcs_climbing']:
                    t.append('FCS')
                return (' !' + '+'.join(t)) if t else ''
            summ = ', '.join('%s:%s/%s%s' % (p, (d['rx'] if d['rx'] is not None else '?'),
                                             d['mode'] or '?', tag(d))
                             for p, d in sorted(li['ports'].items()))
            print('  %-7s med=%s  %s' % (lab, li['peer_median'], summ))
        else:
            print('  %-7s ERROR: %s' % (lab, li.get('error')))


def run_lab(cfg):
    portcmds = '\n'.join(r"  sleep 4; printf ' show interfaces %s\r'" % p for p in cfg['ports'])
    snip = (SNIPPET.replace('__KEX__', SSH_KEX)
                   .replace('__SWITCH__', cfg['switch'])
                   .replace('__PORTCMDS__', portcmds))
    try:
        p = subprocess.run(['ssh', '-o', 'ConnectTimeout=12', '-o', 'BatchMode=yes',
                            cfg['jump'], 'bash', '-s'],
                           input=snip, capture_output=True, text=True, timeout=150)
    except subprocess.TimeoutExpired:
        return None
    return p.stdout if '### SWITCH' in p.stdout else None


def selftest():
    FULL = {'1/5': {'rx': 20, 'fcs': 10, 'link': 'Up'}, '1/6': {'rx': 19, 'fcs': 10, 'link': 'Up'},
            '1/7': {'rx': 20, 'fcs': 10, 'link': 'Up'}, '1/8': {'rx': 9, 'fcs': 10, 'link': 'Up'}}
    M_OK = {p: '100FDx' for p in FULL}
    ports = ['1/5', '1/6', '1/7', '1/8']
    # rate: 9-vs-20 flags after PERSIST, recovers
    lst, ev = {}, []
    for _ in range(PERSIST):
        evaluate('t', ports, FULL, M_OK, lst, ev)
    assert any(e['event'] == 'rate-degraded' and e['port'] == '1/8' for e in ev), 'rate should flag'
    ev2 = []
    good = {p: {'rx': 20, 'fcs': 10, 'link': 'Up'} for p in ports}
    evaluate('t', ports, good, M_OK, lst, ev2)
    assert any(e['event'] == 'rate-recovered' for e in ev2), 'rate should recover'
    # speed: 1/8 at 10FDx flags, back to 100FDx restores
    lst2, ev3 = {}, []
    evaluate('t', ports, good, M_OK, lst2, [])
    m_bad = dict(M_OK); m_bad['1/8'] = '10FDx'
    evaluate('t', ports, good, m_bad, lst2, ev3)
    assert any(e['event'] == 'speed-degraded' and e['port'] == '1/8' for e in ev3), 'speed should flag'
    ev4 = []
    evaluate('t', ports, good, M_OK, lst2, ev4)
    assert any(e['event'] == 'speed-restored' for e in ev4), 'speed should restore'
    # fcs: +30 in one interval flags; +2 settles
    lst3 = {}
    evaluate('t', ports, {p: {'rx': 20, 'fcs': 100} for p in ports}, M_OK, lst3, [])
    ev5 = []
    evaluate('t', ports, {'1/5': {'rx': 20, 'fcs': 100}, '1/6': {'rx': 20, 'fcs': 100},
                          '1/7': {'rx': 20, 'fcs': 100}, '1/8': {'rx': 20, 'fcs': 135}}, M_OK, lst3, ev5)
    assert any(e['event'] == 'fcs-climbing' and e['port'] == '1/8' for e in ev5), 'fcs should flag'
    # idle (all low rate) must not flag rate
    lst4, ev6 = {}, []
    for _ in range(PERSIST + 1):
        evaluate('t', ports, {p: {'rx': 2, 'fcs': 10} for p in ports}, M_OK, lst4, ev6)
    assert not any(e['event'] == 'rate-degraded' for e in ev6), 'idle must not flag rate'
    print('selftest OK: rate(9v20), speed(100->10FDx), FCS(+30), recover/restore, idle-quiet all pass')


if __name__ == '__main__':
    if '--pending' in sys.argv:
        cmd_pending()
    elif '--selftest' in sys.argv:
        selftest()
    else:
        main()
