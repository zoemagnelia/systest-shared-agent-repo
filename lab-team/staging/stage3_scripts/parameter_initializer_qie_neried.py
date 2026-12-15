#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Oct 19 2023

Copied from 2p1 SN0005 initializer with items changed slightly for sim integration
Removed all calibration as it is handled by PDIF now

@author: Tim Duncan
"""

import socket
import numpy as np
import select
import time
import InverterTools as IT

import sys

#network = 145 if '-2' in sys.argv else 144
network=144
fast_giveup = True if '-fast' in sys.argv else False
station_number = sys.argv[1]
if '2' in sys.argv:
	ip_start_arg = 37
	ip_end_arg = 39
elif '3' in sys.argv:
	ip_start_arg = 39
	ip_end_arg = 41
elif '4' in sys.argv:
	ip_start_arg = 41
	ip_end_arg = 43
elif '5' in sys.argv:
	ip_start_arg = 43
	ip_end_arg = 45
elif '6' in sys.argv:
	ip_start_arg = 45
	ip_end_arg = 47
else:
	ip_start_arg = 35
	ip_end_arg = 37

#import InverterTools as IT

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

        if fast_giveup:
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

ip_list = [f'192.168.{network}.%d' % d for d in range(ip_start_arg, ip_end_arg)]
print(ip_start_arg)
print(ip_end_arg)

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

    print("Inverter Station Key: ", inverter)

    if port == 45450:
        # Propulsion
        top_list = [
            #(294, 50),  # Idle I Set Max
            
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
            (8468, 3.5),
            (8469, 100),
            (822, 1),
            #(813, 4000),
        ]

    elif port == 45451:
        # Tilt:
        top_list = [
            #(8009, 1/2), # motor resolver one over pole count
            #(8010, 1/2), # secondary resolver one over pole count
            #(377, 15000),  # Set max
            #(378, -15000),  # Set min
            #(363, 9000),  # Gbx max
            #(364, -1000),  # Gbx min
            #(361, 9000),  # Actuator sensor max
            #(362, -9000),  # Actuator sensor min
            #(432, 4.0),  # max Iq err (A)
            #(8040, 0, True),  # disable tilt fail passive holding logic
            
            #(8040, 0, True),  # disable tilt fail passive holding logic
            #(667, -200000000, True), # in rslvr low PS s4tc1 
            #(669, -2000000000, True), # out rslvr low PS s4tc1
            #(673, 420, True), # out rslvr high sum of squares
            #(3, 1, True), # Clear trip
            
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
            
        ]
        if '2' in inverter or '3' in inverter:
            top_list.extend([
                # control gains updated to mathc sn07 on 8/7/24
                #(323, 400),    # Kp position control 4/27/24
                #(351, 0.003),  # RPM-ctrl Kp, alpha2.5 tilt, 07022024 retune
                #(352, 0.035),  # RPM-ctrl Ki, alpha2.5 tilt, 07022024 retune
                #(397, 30), # iq_ref filter -3dB cutoff 4/27/24
                #(260, 17), # SW I trip limit (from 15.5) 6/22/24
                #(256, 19), # HW I trip limit (from 16.5) 6/22/24
                #(673, 380, True), # output resolver signal upper threshold
                #(670, 200, True), # input resolver low signal threshold
                #(671, 420, True), # input resolver high signal threshold
                
                # position limits
                #(364, IT.tilt_2p1_inboard_propeller_angle_to_actuator_angle(np.deg2rad(-2))),  # Gbx min
                #(362, IT.tilt_2p1_inboard_propeller_angle_to_output_resolver_angle(np.deg2rad(-2))),  # Actuator sensor min
                #(377, IT.tilt_2p1_inboard_propeller_angle_to_actuator_angle(np.deg2rad(94))),  # Set max
                #(378, IT.tilt_2p1_inboard_propeller_angle_to_actuator_angle(np.deg2rad(0))),  # Set min
                #(3, 1, True), # Clear trip
            ])
        else:
            top_list.extend([
                # control gains updated to mathc sn07 on 8/7/24
                #(351, 0.0015),  # RPM-ctrl Kp, alpha2 tilt, 07022024 retune
                #(352, 0.0175),  # RPM-ctrl Ki, alpha2 tilt, 07022024 retune
                #(397, 35), # iq_ref filter -3dB cutoff 4/27/24
                ])
            
        #if 'A' in inverter:
            # Enable follower role:
            # top_list.append((283, 1, True))
            
        #if 'B' in inverter:
            # Enable follower role:
            # top_list.append((283, 0, True))
                
    elif port == 45452:
        # VP
        top_list = [
            #(8009, 1/2), # motor resolver one over pole count
            #(8010, 1/2), # secondary resolver one over pole count
            #(431, 30),  # min ang err (rad)
            #(433, 35),  # cond ang err (rad)
            #(432, 3.0),  # max Iq err (A)
            #(670, 65_000_000, True),
            #(672, 65_000_000, True),
            #(377, 15000),  # Set max
            #(378, -15000),  # Set min
            #(363, 9000),  # Gbx max
            #(364, -1000),  # Gbx min
            #(361, 9000),  # Actuator sensor max
            #(362, -9000),  # Actuator sensor min
            
            # control gains updated to match sn07 on 8/7/24
            #(351, 0.0025),   # RPM-ctrl Kp
            #(352, 0.035),   # RPM-ctrl Ki
            #(323, 650),    # Kp position control
            #(331, 10 * 2000 * 2 * np.pi / 60),  # Position control outmax
            #(274, 2300), # overspeed threshold
            #(440, 3.5),  # I set dyn
            #(363,  478),  # Gbx max
            #(364, -23.21427722),  # Gbx min
            #(361,  0.9),  # Actuator sensor max
            #(362, -0.04377286),  # Actuator sensor min
            #(377, IT.VP_2p1_blade_pitch_to_motor_angle(70)),  # Set max
            #(378, IT.VP_2p1_blade_pitch_to_motor_angle(-3)),  # Set min
            #(667, -2000000000, True), # in rslvr low PS s4tc1
            #(669, -2000000000, True), # out rslvr low PS s4tc1
            #(670, 200, True), # input resolver low signal threshold
            #(671, 420, True), # input resolver high signal threshold
            
            
            #(3, 1, True), # Clear trip
            
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
        ]
        
        #if 'A' in inverter:
            # Enable follower role:
            #top_list.append((283, 0, True))

        #if 'B' in inverter:
            # Enable follower role:
            #top_list.append((283, 1, True))
    
    elif port == 45453:
        # fan:
        top_list = [
            #(370, 4200 / 60 * np.pi * 2 * 10),  # Auto fan max RPM
            #(368, 95),  # Auto fan max temperature
            #(369, 800 / 60 * np.pi * 2 * 10),  # Auto fan min temperature
            #(367, 35),  # Auto fan min temperature
            #(453, 20),  # Auto fan prop torque -> fan RPM feedforward
            #(260, 20),  # I Trip SW. Get it out of the way....
            #(256, 20),  # I Trip HW. Get it out of the way....
            #(3, 1, True),  # fractional pole pair ratio flag
            #(280, 175),  # Forced angle start rpm handoff. Needs to happen before b side starts
            #(415, 3),  # Forced angle start overcurrent ratio - Needs to be higher for emulator
            #(401, 20),	# Udc min trip
            
            #(3, 1, True), # Clear trip
            
            # updated to mathc sn07 on 8/7/24
            #(368, 90),  # Auto fan max temperature
            #(369, 800 / 60 * np.pi * 2 * 10),  # Auto fan min temperature
            #(367, 35),  # Auto fan min temperature
            #(453, 20),  # Auto fan prop torque -> fan RPM feedforward
            #(280, 400), # forced observer to flux handoff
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

for port in range(45450, 45454):

    print('\n --- ' + port_number_to_name(port) + '(' + str(port) + ') ---')

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:

        for ip in ip_list:
            print(ip)

            top_list = get_list(port, ip)

            if len(top_list) == 0:
                continue

            print(top_list)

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
                    #print("Command sent to %s" % ip)
                else:
                    print("WARNING: command not send, return code %d" % rtrn_code)
                    # time.sleep(3)

                if index != len(top_list) - 1:
                    # Only wait if there are more commands for this same port and IP
                    time.sleep(wait_time_dict.get(command_value[0], 0))

