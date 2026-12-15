#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu May  2 22:02:49 2019

@author: Many
"""

import socket
import numpy as np
import InverterTools as IT

import sys

network = 145 if '-2' in sys.argv else 144
fast_giveup = True if '-fast' in sys.argv else False
station_number = sys.argv[1]
if 'A1' in sys.argv:
    ip_start_arg = 20
elif 'A2' in sys.argv:
    ip_start_arg = 21
elif 'A3' in sys.argv:
    ip_start_arg = 22
elif 'A4' in sys.argv:
    ip_start_arg = 23
elif 'R1' in sys.argv:
    ip_start_arg = 28
elif 'R2' in sys.argv:
    ip_start_arg = 29
elif 'R3' in sys.argv:
    ip_start_arg = 30
elif 'R4' in sys.argv:
    ip_start_arg = 31
elif 'R5' in sys.argv:
    ip_start_arg = 32
elif 'R6' in sys.argv:
    ip_start_arg = 33
else:
    ip_start_arg = 20


try:
    from InverterTools import port_number_to_name
except:
    port_number_to_name = lambda _: ' '

# %% Common settings
ip_list = [f'192.168.{network}.%d' % d for d in range(ip_start_arg,ip_start_arg+1)]

# %% List of parameters to send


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

    if port == 45456:
        # Aileron:

        top_list = [
            # gains update to match SN07 8/7/24
            #(323, 33000),  # pos ctrl Kp
            #(351, 0.001),  # RPM ctrl Kp
            #(352, 0.02),  # RPM ctrl Ki  
            
            # additional thresholds
            #(671, 250, True), # input resolver high signal threshold
            #(673, 250, True), # output resolver high signal threshold
            #(667, -2000000000, True), # in rslvr low PS s4tc1 
            #(669, -2000000000, True), # out rslvr low PS s4tc1
            
            # maybe able to remove these
            #(8009, 0.2), # motor resolver one over pole count
            #(8010, 0.5), # secondary resolver one over pole count
            #(460, 11, True),  # input sensor source
            #(461, 13, True),  # output sensor source
            #(455, 1, True),  # fractional pole pair ratio flag
            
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
            # gains update to match SN07 8/7/24
            #(323, 33000),  # pos ctrl Kp
            #(351, 0.001),  # RPM ctrl Kp
            #(352, 0.02),  # RPM ctrl Ki  
            
            # additional thresholds
            #(671, 250, True), # input resolver high signal threshold
            #(673, 250, True), # output resolver high signal threshold
            #(667, -2000000000, True), # in rslvr low PS s4tc1 
            #(669, -2000000000, True), # out rslvr low PS s4tc1
            
            # maybe able to remove these
            #(8009, 0.2), # motor resolver one over pole count
            #(8010, 0.5), # secondary resolver one over pole count
            #(460, 11, True),  # input sensor source
            #(461, 13, True),  # output sensor source
            #(455, 1, True),  # fractional pole pair ratio flag
            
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


# %% Actual sending
for port in range(45450, 45458):

    print('\n --- ' + port_number_to_name(port) + ' ---')

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:

        for ip in ip_list:

            IT.send_commands_to_port(sock, port, ip, get_list(port, ip), fast_giveup=fast_giveup)
