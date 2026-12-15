#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu May  2 22:02:49 2019

@author: Martin
@editor: Gabriel Noah

Revisions
-------------------------
August 29,2023 -- Updated valibration and direction values for the VP in the ITL


"""

import socket
import numpy as np
import select
import time
import InverterTools as IT
import subprocess
import sys
import argparse

parser = argparse.ArgumentParser(description='Send init parameters to inverters')

parser.add_argument('-n', '--network', metavar='NET', type=int, default='144', help='Default: 144  specify 145 for the Green net', dest="network")
parser.add_argument('-f', '--fast', action='store_true', help='Fast giveup on network timeout', dest="fast")
parser.add_argument('-l', '--list', action='store_true', help='List the currently available modes', dest="station_list")
parser.add_argument('station', default="0" )

args = parser.parse_args()

stations = { "1": ["192.168.144.35","192.168.144.36"], "2": "192.168.144.37-38", "3": "192.168.144.39-40", "4": "192.168.144.41-42", "5": "192.168.144.43-44", "6": "192.168.144.45-46", "A2": "192.168.144.21", "A4": "192.168.144.23", "R1": "192.168.144.28", "R3": "192.168.144.30", "R4": "192.168.144.31", "R6": ["192.168.144.33"]}

stations_last_octet = {"1":[35,36],"2":[37,38],"3":[39,40],"4":[41,42],"5":[43,44],"6":[45,46],"A1":[0],"A2":[21],"A3":[0],"A4":[23],"R1":[28],"R3":[30],"R4":[31],"R6":[33]}

if args.station_list:
    for key, ip in stations.items():
        print(key,  ip)
    exit()

if args.station == "0" or args.station not in stations_last_octet:
    print("Invalid station specified. Exiting")
    exit()


try:
    from InverterTools import port_number_to_name
except:
    port_number_to_name = lambda _: ' '


# %% Single argument send functions


def send_payload(sock, target, payload):
    """This function sends a command (that does not require a reply),
    and waits for the confirmation from the inverter"""
    tries = 0
    while tries < 3:

        sock.sendto(payload, target)

        if args.fast:
            wait_time = 0.05
        else:
            wait_time = 0.2 + 0.1 * tries
        has_data = select.select([sock], [], [], wait_time)  # Last number is the time-out to wait for data
        if has_data[0]:
            data = sock.recv(4096)
            if len(data) != 4:
                print("Reply with wrong length while sending command")
                return 2
            return 0;

        tries += 1

    print("Warning: unable to send command!")
    return 1


# %% Single argument send functions

def send_single_float_argument_command(connection, command_number, value, to_main_core=False):
    assert command_number > 0 and command_number < 65536, "Command number out of bounds"

    # Form packet:
    # - the command (four bytes)
    # - the value as a single float number (four bytes)

    value = np.array(value, dtype=np.single)  # convert to single
    if to_main_core:
        payload = bytes([command_number % 256, command_number // 256, 0, 0xFF]) + value.tobytes()
    else:
        payload = bytes([command_number % 256, command_number // 256, 0, 0]) + value.tobytes()

    return send_payload(connection['sock'], connection['host'], payload)


def send_single_int_argument_command(connection, command_number, value, to_main_core=False):
    assert command_number > 0 and command_number < 65536, "Command number out of bounds"

    # Form packet:
    # - the command (four bytes)
    # - the value as a single long number (four bytes)
    value = np.array(value, dtype=np.int32)
    if to_main_core:
        payload = bytes([command_number % 256, command_number // 256, 0, 0xFF]) + value.tobytes()
    else:
        payload = bytes([command_number % 256, command_number // 256, 0, 0]) + value.tobytes()

    return send_payload(connection['sock'], connection['host'], payload)


def send_single_uint_argument_command(connection, command_number, value, to_main_core=False):
    assert command_number > 0 and command_number < 65536, "Command number out of bounds"

    # Form packet:
    # - the command (four bytes)
    # - the value as a single long number (four bytes)
    value = np.array(value, dtype=np.uint32)
    if to_main_core:
        payload = bytes([command_number % 256, command_number // 256, 0, 0xFF]) + value.tobytes()
    else:
        payload = bytes([command_number % 256, command_number // 256, 0, 0]) + value.tobytes()

    return send_payload(connection['sock'], connection['host'], payload)


# %% Common settings

# IPs for QI station
ip_list = [f'192.168.{args.network}.%d' % d for d in stations_last_octet[args.station]]  
#ip_list = [f'192.168.{args.network}.%d' % d for d in range(ip_start, ip_end)]  
#ip_list += [f'192.168.{args.network}.%d' % d for d in range(20, 22)]  # Ailerons
#ip_list += [f'192.168.{args.network}.%d' % d for d in range(28, 34)]  # Ruddervators

print("\nStation: " + args.station, end=' ')
print(ip_list)
print("===============================================")

# %% List of parameters to send


f_ctrl = 40e3;


def get_list(port, IP):
    last_octet = int(IP.split('.')[-1])

    # To reduce human errors, convert the last_octet (e.g. 35-46) to 1A, 1B, 2A, 2B etc
    # Ax for Ailerons A1-A4
    # Rx for Ruddervators R1-R6
    # Fx for flaps F1-F4
    if 34 < last_octet < 47:
        # Quad inverter:
        zerob = int(last_octet) - 35  # Will be 0,1,2,3,4,....
        nacelle = (zerob // 2) + 1  # will be 1,1,2,2,3,.....
        suffix = 'B' if zerob % 2 else 'A'
        inverter = "%d%s" % (nacelle, suffix)

        if port < 45450 or port > 45453:
            return []

    elif 19 < last_octet < 24:
        # Aileron
        zerob = int(last_octet) - 19  # Will be 1,2,3,4.
        inverter = f"A{zerob}"

        if port != 45456:
            return []

    elif 27 < last_octet < 34:
        # Ruddervator
        zerob = int(last_octet) - 27  # Will be 1,2,3,4,5,6
        inverter = f"R{zerob}"

        if port != 45457:
            return []

    else:
        raise Exception("IP address unknown")

    #print("Inverter Station Key: ", inverter)

    if port == 45450:
        # Propulsion
        top_list = [
            (292, 0.25), # idle controller b gain, normally == 1
            (293, 0.50), # idle controller d gain, normally == 2
            (294, 50.0), # idle controller Imax, normally == 50
            (822, 1.0), # enable short action function
            #(813, 4000), # dv/dt threshold

            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
        ]
        
    elif port == 45452:
        # VP
        print('Variable Pitch tuning & calibration')

        top_list = [
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
        ]
        
    elif port == 45451:
        # Tilt:
        print ('Tilt tuning & calibration')

        top_list = [
            #(260, 17), # SW I trip lim
            #(256, 19), # HW I trip lim
            
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
        ]
        

        if '2' in inverter or '3' in inverter:
            pass
            top_list.extend([
                
            ])
        else:
            pass
            top_list.extend([
                
            ])

    elif port == 45456:
        # Ailerons:
        
        top_list = [
                #(3, 1, True), # Clear trip
                
                #(8362, 0.0215213), # SlewingFilterB0
                #(8363, 0.0215213), # SlewingFilterB1
                #(8364, 0.0), # SlewingFilterB2
                #(8365, 1.0), # SlewingFilterA0
                #(8366, -0.9569573), # SlewingFilterA1
                #(8367, 0.0), # SlewingFilterA2
                ]          
        
    elif port == 45457:
        # Ruddervator:
        
        top_list = [
                #(3, 1, True), # Clear trip
                
                #(8362, 0.0215213), # SlewingFilterB0
                #(8363, 0.0215213), # SlewingFilterB1
                #(8364, 0.0), # SlewingFilterB2
                #(8365, 1.0), # SlewingFilterA0
                #(8366, -0.9569573), # SlewingFilterA1
                #(8367, 0.0), # SlewingFilterA2
                ]
            
    else:
        top_list = []
        
    return top_list


# %% Wait time parameters
# Some commands need a wait time after the command

# Each entry: ID, wait time in seconds
wait_time_dict = {
    387: 0.25,  # MEMS access control
    388: 0.25,  # MEMS config
    390: 1.0,  # sum of current trip level
}

# %% Actual sending

for port in range(45450, 45458):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:

        for ip in ip_list:

            #print('\n --- ' + port_number_to_name(port))

            top_list = get_list(port, ip)
            if len(top_list) > 0:
                print('\nSending ---> ' + ip)
                print(top_list)

            if len(top_list) == 0:
                continue

            connection = {'sock': sock, 'host': (ip, port)}

            for index, command_value in enumerate(top_list):

                if len(command_value) == 2:
                    send_as_uint = False
                    to_main_core = False
                elif len(command_value) == 3:
                    send_as_uint = command_value[2]
                    to_main_core = False
                else:
                    send_as_uint = command_value[2]
                    to_main_core = command_value[3]

                if send_as_uint:
                    rtrn_code = send_single_uint_argument_command(connection, command_value[0], command_value[1],
                                                                  to_main_core)
                else:
                    rtrn_code = send_single_float_argument_command(connection, command_value[0], command_value[1],
                                                                   to_main_core)

                if not rtrn_code:
                    p=1
                    # print("Command sent to %s" % ip)
                #else:
                    #print("WARNING: command not send, return code %d" % rtrn_code)
                    # time.sleep(3)

                if index != len(top_list) - 1:
                    # Only wait if there are more commands for this same port and IP
                    time.sleep(wait_time_dict.get(command_value[0], 0))
# %%
