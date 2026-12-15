---
name: lab-bringup-gotchas
description: "Lab bring-up gotchas — Backdoor GUI needs the separate InverterGUIs repo cloned to ~/InverterGUIs (SSH URL, HTTPS has no creds); sim-PC dnsmasq is an ubuntu-fan/docker artifact, not lab-required"
metadata:
  node_type: memory
  type: reference
  originSessionId: 91428b58-db42-452e-a2db-5769170795c4
  modified: 2026-12-14T16:53:45.899Z
---

Two recurring new-lab bring-up gotchas, both hit on CRITL 2026-12 (Diego Fallas setup):

**1. Backdoor GUI "Could not find ControlGUI directory".** `InverterGUIs` is a SEPARATE repo (`git.na.joby.aero/Joby/InverterGUIs`, master) — NOT part of the Joby monorepo (`~/Joby/Joby`). The Backdoor GUI Launcher ([[mcl-testconductor-poe]], [[joby-paths-resolver]]) looks for `InverterGUIs/ControlGUI` under the monorepo + fallbacks `~/InverterGUIs/ControlGUI` and `~/Documents/InverterGUIs/ControlGUI`. Fix on the MAINT PC: `GIT_SSH_COMMAND="ssh -o BatchMode=yes" git clone git@git.na.joby.aero:Joby/InverterGUIs.git ~/InverterGUIs`. **Use the SSH URL** — maint PCs have an SSH key registered with git.na.joby.aero but NO stored HTTPS creds (HTTPS clone prompts for a username and fails). From the Windows box this is a two-hop: `ssh systest-dev01` → `ssh -i ~/.ssh/id_ed25519 itl.service@<maint-ip>`.

**2. `service dnsmasq restart` fails on the SIM PC ("Unit dnsmasq.service not found") but works on the MAINT PC.** HARMLESS / expected to differ. dnsmasq's real lab role is on the MAINT PC (DHCP/DNS for the lab). On the SIM PC dnsmasq only exists if `ubuntu-fan` is installed (it binds dnsmasq to `docker0` only — no lab function). SCITL2 sim has ubuntu-fan; CRITL sim didn't, so no dnsmasq.service there — but the sim containers run fine without it. So that bring-up step is really a maint-PC step; the sim-PC error is harmless. PARITY FIX (done on CRITL sim 2026-12-14): the service unit comes from the `dnsmasq` PACKAGE (/lib/systemd/system/dnsmasq.service), NOT ubuntu-fan — ubuntu-fan only supplies the /etc/dnsmasq.d/ docker0 config. So full parity = `sudo apt-get install -y dnsmasq ubuntu-fan` on the sim PC (passwordless sudo + apt reachable on sim PCs). dnsmasq then binds docker0 (bind-interfaces), no lab role, no systemd-resolved :53 conflict. Installing it did NOT disturb the running sim containers (they cycle on their own — `simulation_lab_launcher`/`act_local_api` restart periodically, so a transient container-count dip is normal, not damage).

CRITL: sim=joby@10.29.96.64, maint=itl.service@10.29.96.202. See [[lab-device-ip-map]].
