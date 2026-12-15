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
top_list = []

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
            # idle controller reduced gain
            (3, 1, True)
            #(292, 0.25), # idle controller b gain, normally == 1
            #(293, 0.5), # idle controller d gain, normally == 2
            #(294, 50.0) # idle controller Imax, normally == 50
            #(822, 1.0), # enable short action function
            #(813, 4000), # dv/dt threshold
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
        ]

    elif port == 45453:
        # fan:
        top_list = [
            (3, 1, True)
        ]

    elif port == 45452:
        # VP
        print('Variable Pitch tuning & calibration')

        top_list = [
            #(304, 500), # input pos
            (363, 517), # Gbx max ang(rad)
            (3, 1, True)
            #(693, 1, -14885284) # Hall sensor feedback lower limit
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
            #(8098, -2.175) # pitch sync gear ratio 
        ]
        
        if '1A' in inverter:
            cal_dict = {
                '1A' : np.array([-3.141593, -3.04186, -2.942127, -2.842394, -2.74266, -2.642927, -2.543194, -2.443461, 
		-2.343728, -2.243995, -2.144262, -2.044529, -1.944796, -1.845062, -1.745329, -1.645596, 
		-1.545863, -1.44613, -1.346397, -1.246664, -1.146931, -1.047198, -0.9474645, -0.8477314, 
		-0.7479983, -0.6482651, -0.5485321, -0.448799, -0.3490659, -0.2493328, -0.1495997, -0.04986655, 
		0.04986655, 0.1495997, 0.2493328, 0.3490659, 0.448799, 0.5485321, 0.6482651, 0.7479983, 
		0.8477314, 0.9474645, 1.047198, 1.146931, 1.246664, 1.346397, 1.44613, 1.545863, 
		1.645596, 1.745329, 1.845062, 1.944796, 2.044529, 2.144262, 2.243995, 2.343728, 
		2.443461, 2.543194, 2.642927, 2.74266, 2.842394, 2.942127, 3.04186, 3.141593])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='X')
            # if offset is not None:
                # top_list.append((8003, offset))
            
            cal_dict = {
                '1A' : np.array([-3.141593, -3.045679, -2.94975, -2.853849, -2.757798, -2.661073, -2.563271, -2.46422, 
		-2.363945, -2.262487, -2.159722, -2.055735, -1.951198, -1.846896, -1.74312, -1.639855, 
		-1.537373, -1.43591, -1.335302, -1.235408, -1.135869, -1.036248, -0.9361804, -0.8352831, 
		-0.7334239, -0.6308021, -0.5275094, -0.4234652, -0.3190157, -0.2151133, -0.11229306, -0.010596603, 
		0.09016354, 0.190199, 0.2895925, 0.388491, 0.4874589, 0.5869678, 0.6871757, 0.7880746, 
		0.8897992, 0.9925833, 1.096208, 1.199819, 1.302452, 1.403674, 1.503528, 1.601971, 
		1.698892, 1.79448, 1.889001, 1.982865, 2.076545, 2.170526, 2.265403, 2.361379, 
		2.458228, 2.555695, 2.653758, 2.752259, 2.850727, 2.948549, 3.045414, 3.141593])
            }

            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='Y')
            # if offset is not None:
                # top_list.append((8004, offset))             
            
            top_list.extend([
                # (310, 1, 1), # inverse motor direction
                # (314, 1, 1), # inverse motor sensor direction
                # (302, -1.4557), # MSO
                # (312, 1, 1), # inverse actuator sensor direction
                # (313, 1.935) # ASO
        
            ])
        elif '1B' in inverter:
            cal_dict = {
                '1B' : np.array([-3.141593, -3.04186, -2.942127, -2.842394, -2.74266, -2.642927, -2.543194, -2.443461,
		-2.343728, -2.243995, -2.144262, -2.044529, -1.944796, -1.845062, -1.745329, -1.645596,
		-1.545863, -1.44613, -1.346397, -1.246664, -1.146931, -1.047198, -0.9474645, -0.8477314,
		-0.7479983, -0.6482651, -0.5485321, -0.448799, -0.3490659, -0.2493328, -0.1495997, -0.04986655,
		0.04986655, 0.1495997, 0.2493328, 0.3490659, 0.448799, 0.5485321, 0.6482651, 0.7479983,
		0.8477314, 0.9474645, 1.047198, 1.146931, 1.246664, 1.346397, 1.44613, 1.545863,
		1.645596, 1.745329, 1.845062, 1.944796, 2.044529, 2.144262, 2.243995, 2.343728,
		2.443461, 2.543194, 2.642927, 2.74266, 2.842394, 2.942127, 3.04186, 3.141593])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='X')
            # if offset is not None:
                # top_list.append((8003, offset))
            
            cal_dict = {
                '1B' : np.array([-3.141593, -3.044548, -2.948597, -2.853517, -2.758729, -2.663976, -2.569452, -2.475302,
		-2.381602, -2.287976, -2.193865, -2.099229, -2.003938, -1.907609, -1.80988, -1.710553,
		-1.609518, -1.506655, -1.402026, -1.296289, -1.190145, -1.084015, -0.9779601, -0.8723015,
		-0.7677891, -0.6648541, -0.5630821, -0.461867, -0.3608854, -0.2602464, -0.1598926, -0.05959683,
		0.04038767, 0.1395669, 0.2376397, 0.3346689, 0.4310268, 0.5269104, 0.6222261, 0.7169541,
		0.8114798, 0.9064314, 1.001952, 1.098279, 1.19581, 1.294822, 1.395429, 1.497591,
		1.601022, 1.705546, 1.810854, 1.916293, 2.021597, 2.126891, 2.232207, 2.336892,
		2.440231, 2.542379, 2.643773, 2.744703, 2.845123, 2.944739, 3.04353, 3.141593])
            }

            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='Y')
            # if offset is not None:
                # top_list.append((8004, offset))
                            
            top_list.extend([
                # (310, 1, 1), # inverse motor direction
                # (314, 0, 1), # inverse motor sensor direction
                # (302, -2.1515), # MSO
                # (312, 0, 1), # inverse actuator sensor direction
                # (313, 1.95) # ASO
                

            ])
        elif '6' in inverter:
            top_list.extend([
        
            ])
        elif '3A' in inverter:        
            # cal_dict = {'6A' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '3A' : np.array([-3.141593, -3.04186, -2.942127, -2.842394, -2.74266, -2.642927, -2.543194, -2.443461, 
                -2.343728, -2.243995, -2.144262, -2.044529, -1.944796, -1.845062, -1.745329, -1.645596, 
                -1.545863, -1.44613, -1.346397, -1.246664, -1.146931, -1.047198, -0.9474645, -0.8477314, 
                -0.7479983, -0.6482651, -0.5485321, -0.448799, -0.3490659, -0.2493328, -0.1495997, -0.04986655, 
                0.04986655, 0.1495997, 0.2493328, 0.3490659, 0.448799, 0.5485321, 0.6482651, 0.7479983, 
                0.8477314, 0.9474645, 1.047198, 1.146931, 1.246664, 1.346397, 1.44613, 1.545863, 
                1.645596, 1.745329, 1.845062, 1.944796, 2.044529, 2.144262, 2.243995, 2.343728, 
                2.443461, 2.543194, 2.642927, 2.74266, 2.842394, 2.942127, 3.04186, 3.141593])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='X')
            # if offset is not None:
            #     top_list.append((8003, offset))
            
            cal_dict = {
                '3A' : np.array([-3.141593, -3.042997, -2.942352, -2.839628, -2.735592, -2.631023, -2.526385, -2.422185, 
                -2.319392, -2.218862, -2.120366, -2.023148, -1.926959, -1.83199, -1.737728, -1.6432, 
                -1.547558, -1.450782, -1.353166, -1.254823, -1.155541, -1.055306, -0.9547874, -0.8547223, 
                -0.7551224, -0.6556475, -0.5564901, -0.4581201, -0.3604067, -0.2628591, -0.1650871, -0.06675925, 
                0.0324368, 0.1330272, 0.2355275, 0.3396453, 0.4445243, 0.5499314, 0.6560802, 0.7621376, 
                0.8666779, 0.9692762, 1.070284, 1.170051, 1.268537, 1.365756, 1.462355, 1.559335, 
                1.657033, 1.755211, 1.853837, 1.953439, 2.054374, 2.156141, 2.257835, 2.358797, 
                2.458919, 2.558196, 2.656441, 2.753659, 2.850366, 2.947106, 3.044101, 3.141593])
            }

            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='Y')
            # if offset is not None:
            #     top_list.append((8004, offset))        
        
        elif '3B' in inverter:
            # cal_dict = {'6B' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '3B' : np.array([-3.141593, -3.04186, -2.942127, -2.842394, -2.74266, -2.642927, -2.543194, -2.443461, 
                -2.343728, -2.243995, -2.144262, -2.044529, -1.944796, -1.845062, -1.745329, -1.645596, 
                -1.545863, -1.44613, -1.346397, -1.246664, -1.146931, -1.047198, -0.9474645, -0.8477314, 
                -0.7479983, -0.6482651, -0.5485321, -0.448799, -0.3490659, -0.2493328, -0.1495997, -0.04986655, 
                0.04986655, 0.1495997, 0.2493328, 0.3490659, 0.448799, 0.5485321, 0.6482651, 0.7479983, 
                0.8477314, 0.9474645, 1.047198, 1.146931, 1.246664, 1.346397, 1.44613, 1.545863, 
                1.645596, 1.745329, 1.845062, 1.944796, 2.044529, 2.144262, 2.243995, 2.343728, 
                2.443461, 2.543194, 2.642927, 2.74266, 2.842394, 2.942127, 3.04186, 3.141593 ])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='X')
            # if offset is not None:
            #     top_list.append((8003, offset))
        
            # cal_dict = {'6B' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '3B' : np.array([-3.141593, -3.044621, -2.946064, -2.845444, -2.742311, -2.636627, -2.529023, -2.42038, 
                -2.311559, -2.203076, -2.095802, -1.991151, -1.889974, -1.79187, -1.695844, -1.601355, 
                -1.508223, -1.415853, -1.323286, -1.229985, -1.135907, -1.041311, -0.9464235, -0.8508248, 
                -0.754247, -0.6571669, -0.5603241, -0.4637794, -0.3670859, -0.2702005, -0.1733059, -0.07616876, 
                0.02169687, 0.12091286, 0.2220075, 0.325044, 0.4301415, 0.5373996, 0.6464119, 0.7564026, 
                0.8668827, 0.9774846, 1.087093, 1.194082, 1.297853, 1.398803, 1.497521, 1.594171, 
                1.688778, 1.782238, 1.875817, 1.970153, 2.065214, 2.160933, 2.257846, 2.35628, 
                2.45584, 2.55562, 2.654933, 2.753701, 2.851895, 2.949106, 3.045406, 3.141593])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='Y')
            # if offset is not None:
            #     top_list.append((8004, offset))
            # top_list.append((3, 1, True)) # Clear trip

        
    elif port == 45451:
        # Tilt:
        print ('Tilt tuning & calibration')

        top_list = [
            #(260, 17), # SW I trip lim
            #(256, 19), # HW I trip lim
            (3, 1, True),
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
            
            # (258, 36.7001), # Q-axis current controller Kp
            # (259, 22355.6), # Q-axis current controller Ki
            # (457, 0.2), # Omega Kp (0.4 single sided)
            # (355, 0), # Omega Kd
            # (459, 37.6991), # Omega Wz
            # (323, 35), #Theta Kp
        ]
        

        if '2' in inverter: # or '3' in inverter:
            pass
            top_list.extend([
                
            ])
        elif '6A' in inverter:
                    # -- Output sensor LUT, x axis --
            cal_dict = {
                 # !!!!! Auto generated code start !!!!!!
                '6A': np.array(
                     [-3.141593,0.000000,0.029756,0.059513,0.089269,0.119026,0.148782,0.178539,0.208295,0.238051,
                      0.267808,0.297564,0.327321,0.357077,0.386834,0.416590,0.446346,0.476103,0.505859,0.535616,0.565372,
                      0.595129,0.624885,0.654642,0.684398,0.714154,0.743911,0.773667,0.803424,0.833180,0.862937,0.892693,
                      0.922449,0.952206,0.981962,1.011719,1.041475,1.071232,1.100988,1.130744,1.160501,1.190257,1.220014,
                      1.249770,1.279527,1.309283,1.339039,1.368796,1.398552,1.428309,1.458065,1.487822,1.517578,1.547335,
                      1.577091,1.606847,1.636604,1.666360,1.696117,1.725873,1.755630,1.785386,1.815142,3.141593]

                    # [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
                    ),
                # !!!!! Auto generated code end !!!!!!
                    }                            
            offset = cal_dict.get(inverter, None)
            # if offset is not None:
                # top_list.append((8005, offset))
            
                
            # -- Output sensor LUT, y axis --
            cal_dict = {
                # !!!!! Auto generated code start !!!!!!
                '6A': np.array(
                     [-3.141593,0.037399,0.063609,0.090181,0.118039,0.148648,0.182724,0.216535,0.246783,0.274301,
                      0.300705,0.326820,0.353449,0.381359,0.412018,0.446279,0.479720,0.509408,0.536668,0.562941,0.588859,
                      0.615259,0.643129,0.673905,0.707875,0.740973,0.770525,0.797585,0.823589,0.849238,0.875520,0.902923,
                      0.932874,0.966228,0.999129,1.028309,1.055095,1.080876,1.106445,1.132238,1.159334,1.189128,1.222304,
                      1.255757,1.285908,1.313481,1.339597,1.365500,1.392018,1.419836,1.450114,1.484236,1.518544,1.548792,
                      1.576450,1.603272,1.629800,1.656619,1.684993,1.716581,1.751254,1.785085,1.815896,3.141593]

                    # [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
                    ),
                # !!!!! Auto generated code end !!!!!!
                    }                            
            offset = cal_dict.get(inverter, None)
            # if offset is not None:
            #    top_list.append((8006, offset))

                    # -- Input sensor LUT, x axis --
            cal_dict = {
                 # !!!!! Auto generated code start !!!!!!
                '1A': np.array(
                    [-3.14159265, -3.04185955, -2.94212645, -2.84239335, -2.74266025,
                    -2.64292715, -2.54319405, -2.44346095, -2.34372785, -2.24399475,
                    -2.14426165, -2.04452855, -1.94479545, -1.84506235, -1.74532925,
                    -1.64559615, -1.54586305, -1.44612995, -1.34639685, -1.24666375,
                    -1.14693065, -1.04719755, -0.94746445, -0.84773135, -0.74799825,
                    -0.64826515, -0.54853205, -0.44879895, -0.34906585, -0.24933275,
                    -0.14959965, -0.04986655,  0.04986655,  0.14959965,  0.24933275,
                    0.34906585,  0.44879895,  0.54853205,  0.64826515,  0.74799825,
                    0.84773135,  0.94746445,  1.04719755,  1.14693065,  1.24666375,
                    1.34639685,  1.44612995,  1.54586305,  1.64559615,  1.74532925,
                    1.84506235,  1.94479545,  2.04452855,  2.14426165,  2.24399475,
                    2.34372785,  2.44346095,  2.54319405,  2.64292715,  2.74266025,
                    2.84239335,  2.94212645,  3.04185955,  3.14159265]
                    # [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
                    ),
                # !!!!! Auto generated code end !!!!!!
                    }                            
            offset = cal_dict.get(inverter, None)
            # if offset is not None:
            #     top_list.append((8007, offset))
            
                
            # -- Input sensor LUT, y axis --
            cal_dict = {
                # !!!!! Auto generated code start !!!!!!
                '1A': np.array(
                    [-3.14159265, -3.04294563, -2.94723708, -2.84951508, -2.75187556,
                    -2.65606677, -2.55678959, -2.45884986, -2.36048165, -2.25985317,
                    -2.1621884 , -2.06225262, -1.96225554, -1.8640511 , -1.76259974,
                    -1.66323195, -1.56315504, -1.46169858, -1.36322978, -1.26244488,
                    -1.16301015, -1.0646697 , -0.96372871, -0.86566898, -0.76624453,
                    -0.66628435, -0.56932592, -0.47022702, -0.37304173, -0.27660314,
                    -0.17761651, -0.08136529,  0.01634845,  0.11499194,  0.21130235,
                    0.31064893,  0.40906314,  0.50725127,  0.60906643,  0.70900111,
                    0.81136061,  0.91437449,  1.01561122,  1.12002422,  1.22191442,
                    1.32503806,  1.42918087,  1.53083479,  1.63550719,  1.7378134 ,
                    1.84030138,  1.94415741,  2.04505252,  2.14865285,  2.25032648,
                    2.3514618 ,  2.45432615,  2.55333606,  2.65353139,  2.75227233,
                    2.84873102,  2.94795664,  3.04473364,  3.14159265]
                    # [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
                    ),
                # !!!!! Auto generated code end !!!!!!
                    }                            
            offset = cal_dict.get(inverter, None)
            # if offset is not None:
            #    top_list.append((8008, offset))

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
                #(23, 0)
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
                #(23, 0)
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
                #print(command_value,len(command_value))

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
