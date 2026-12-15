set +e
echo "### WEBSERVICE"
curl -s -m 8 "http://10.1.187.96:8080/webservice/data"; echo
echo "### REACH"
for ip in 10.1.187.128 10.1.187.129 10.1.187.130 10.1.187.131; do
  ping -c1 -W1 $ip >/dev/null 2>&1 && r=up || r=DOWN
  timeout 2 bash -c "echo > /dev/tcp/$ip/502" 2>/dev/null && m=502open || m=502CLOSED
  echo "$ip $r $m"
done
echo "### SWITCH"
set -a; source ~/Documents/lab-automation/.env 2>/dev/null; set +a
export SSHPASS="${SWITCH_PASS_SWNET01:-$SWITCH_PASS}"
KEX="-o KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1 -o HostKeyAlgorithms=+ssh-rsa,ssh-dss -o PubkeyAcceptedAlgorithms=+ssh-rsa -o Ciphers=+aes128-cbc,3des-cbc -o MACs=+hmac-sha1"
SSHOPTS="-tt -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 $KEX"
{
  sleep 3; printf ' no page\r'
  sleep 2; printf ' show interfaces 2/10\r'
  sleep 7; printf ' show interfaces 1/5\r'
  sleep 7; printf ' show interfaces 1/6\r'
  sleep 7; printf ' show interfaces 1/7\r'
  sleep 7; printf ' show interfaces 1/8\r'
  sleep 7; printf ' exit\r'
  sleep 2
} | sshpass -e ssh $SSHOPTS manager@10.1.187.2 2>&1 | sed -r "s/\x1B\[[0-9;?]*[a-zA-Z]//g; s/\x1B[=>()][A-Za-z0-9]?//g" | tr -d '\r'
