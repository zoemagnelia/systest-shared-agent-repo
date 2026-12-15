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
            (292, 0.25), # idle controller b gain, normally == 1
            (293, 0.5), # idle controller d gain, normally == 2
            (294, 50.0) # idle controller Imax, normally == 50
            #(822, 1.0), # enable short action function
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
            (304, 500), # input pos
            (363, 510), # Gbx max ang(rad)
            (3, 1, True)
            #(8362, 0.0220266), # SlewingFilterB0
            #(8363, 0.0220266), # SlewingFilterB1
            #(8364, 0.0), # SlewingFilterB2
            #(8365, 1.0), # SlewingFilterA0
            #(8366, -0.955946), # SlewingFilterA1
            #(8367, 0.0), # SlewingFilterA2
        ]
        
        if '1' in inverter:
            top_list.extend([
        
            ])
        elif '3' in inverter:
            top_list.extend([
        
            ])
        elif '6A' in inverter:        
            # -- Input sensor LUT, x axis --  
            # cal_dict = {'6A': np.array([-3.14159265, -3.04185955, -2.94212645, -2.84239335, 
            # -2.74266025, -2.64292715, -2.54319405, -2.44346095, -2.34372785, 
            # -2.24399475, -2.14426165, -2.04452855, -1.94479545, -1.84506235, 
            # -1.74532925, -1.64559615, -1.54586305, -1.44612995, -1.34639685, 
            # -1.24666375, -1.14693065, -1.04719755, -0.94746445, -0.84773135, 
            # -0.74799825, -0.64826515, -0.54853205, -0.44879895, -0.34906585, 
            # -0.24933275, -0.14959965, -0.04986655,  0.04986655, 0.14959965, 
            # 0.24933275, 0.34906585,  0.44879895,  0.54853205,  0.64826515, 
            # 0.74799825, 0.84773135,  0.94746445,  1.04719755,  1.14693065, 
            # 1.24666375, 1.34639685,  1.44612995,  1.54586305,  1.64559615, 
            # 1.74532925, 1.84506235,  1.94479545, 2.04452855,  2.14426165, 
            # 2.24399475, 2.34372785,  2.44346095,  2.54319405,  2.64292715, 
            # 2.74266025, 2.84239335,  2.94212645,  3.04185955,  3.14159265])}
            # cal_dict = {'6A' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '6A' : np.array([-3.14159265, -3.04185955, -2.94212645, -2.84239335, -2.74266025,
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
                2.84239335,  2.94212645,  3.04185955,  3.14159265])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='X')
            # if offset is not None:
            #     top_list.append((8003, offset))
            
            
            # cal_dict = {'6A': np.array([-3.14159265, -3.04211509, -2.94176689, -2.84099209, -2.74040012,
            # -2.64046689, -2.54160803, -2.44367241, -2.34622841, -2.24876275,
            # -2.15084922, -2.05203643, -1.95193642, -1.85021597, -1.74714865,
            # -1.64313961, -1.53862072, -1.43342631, -1.32776918, -1.22242944,
            # -1.11829127, -1.01593373, -0.91528608, -0.81591406, -0.71743246,
            # -0.61938452, -0.52131697, -0.42273143, -0.32318925, -0.2227423,
            # -0.1217909 , -0.02073151,  0.08028878,  0.18145063,  0.28254218,
            # 0.38294538,  0.48224866,  0.58037071,  0.67753855,  0.77415735,
            # 0.8707058 ,  0.96743431,  1.06446857,  1.16220355,  1.26111521,
            # 1.36122765,  1.4621295 ,  1.56326083,  1.66436053,  1.76578006,
            # 1.86736131,  1.96862625,  2.06896001,  2.16808306,  2.26605044,
            # 2.3629436 ,  2.45899009,  2.55466045,  2.65051961,  2.74720111,
            # 2.84498996,  2.94355983,  3.04251001,  3.14159265])}
            # cal_dict = {'6A' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '6A' : np.array([-3.14159265, -3.03719707, -2.93074192, -2.82360597, -2.71732011,
                -2.61193066, -2.5073053 , -2.40403311, -2.30284938, -2.20310066,
                -2.10383944, -2.00453253, -1.90571226, -1.80772335, -1.70939325,
                -1.60995898, -1.50939159, -1.40767039, -1.30564406, -1.20418961,
                -1.10387723, -1.00547292, -0.90898736, -0.81439429, -0.72119124,
                -0.62894661, -0.53778675, -0.44737196, -0.35727976, -0.26742083,
                -0.176937  , -0.08537313,  0.00797755,  0.10370167,  0.20178742,
                0.3008609 ,  0.40020662,  0.49954543,  0.59915124,  0.69875913,
                0.79739407,  0.89492201,  0.99223031,  1.09014425,  1.18873095,
                1.28749481,  1.38668884,  1.48739613,  1.59009534,  1.69529277,
                1.80231378,  1.9099203 ,  2.01802442,  2.1249459 ,  2.23022846,
                2.33401855,  2.43652522,  2.53815253,  2.63894769,  2.73913945,
                2.83896679,  2.93882549,  3.03949175,  3.14159265])
            }

            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='Y')
            # if offset is not None:
            #     top_list.append((8004, offset))        
        
        elif '6B' in inverter:
            # cal_dict = {'6B': np.array([-3.14159265, -3.04185955, -2.94212645, -2.84239335, -2.74266025,
            #     -2.64292715, -2.54319405, -2.44346095, -2.34372785, -2.24399475,
            #     -2.14426165, -2.04452855, -1.94479545, -1.84506235, -1.74532925,
            #     -1.64559615, -1.54586305, -1.44612995, -1.34639685, -1.24666375,
            #     -1.14693065, -1.04719755, -0.94746445, -0.84773135, -0.74799825,
            #     -0.64826515, -0.54853205, -0.44879895, -0.34906585, -0.24933275,
            #     -0.14959965, -0.04986655,  0.04986655,  0.14959965,  0.24933275,
            #     0.34906585,  0.44879895,  0.54853205,  0.64826515,  0.74799825,
            #     0.84773135,  0.94746445,  1.04719755,  1.14693065,  1.24666375,
            #     1.34639685,  1.44612995,  1.54586305,  1.64559615,  1.74532925,
            #     1.84506235,  1.94479545,  2.04452855,  2.14426165,  2.24399475,
            #     2.34372785,  2.44346095,  2.54319405,  2.64292715,  2.74266025,
            #     2.84239335,  2.94212645,  3.04185955,  3.14159265])}
            # cal_dict = {'6B' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '6B' : np.array([-3.14159265, -3.04185955, -2.94212645, -2.84239335, -2.74266025,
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
                2.84239335,  2.94212645,  3.04185955,  3.14159265])
            }
            offset = IT.decimate_table(cal_dict.get(inverter, None), inverter=inverter, axis='X')
            # if offset is not None:
            #     top_list.append((8003, offset))
        
            # -- Input sensor LUT, y axis --
            # cal_dict = {'6B': np.array([-3.14159265, -3.03986563, -2.93609057, -2.83072651, -2.72470303,
            # -2.61894866, -2.51390863, -2.41001069, -2.3081138 , -2.20925002,
            # -2.11333305, -2.01954072, -1.92713804, -1.83523716, -1.74362527,
            # -1.65163439, -1.55891965, -1.46413802, -1.36678966, -1.26714751,
            # -1.16573237, -1.06267788, -0.95827565, -0.85334304, -0.74876587,
            # -0.64565434, -0.54471632, -0.44582427, -0.34810695, -0.25070197,
            # -0.15315803, -0.05536888,  0.04280069,  0.14243912,  0.24398623,
            # 0.34697906,  0.45059695,  0.55456156,  0.65846729,  0.76137701,
            # 0.86192045,  0.95941998,  1.05431068,  1.14757145,  1.2399622,
            # 1.33237514,  1.42488624,  1.51804799,  1.61249518,  1.70961054,
            # 1.80948902,  1.91161598,  2.01557968,  2.12086308,  2.22668981,
            # 2.33243061,  2.4371311 ,  2.54005766,  2.64124063,  2.74125121,
            # 2.84082451,  2.94064463,  3.04089553,  3.14159265])}
            # cal_dict = {'6B' : np.array(
            #     [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
            # )}
            cal_dict = {
                '6B' : np.array([-3.14159265, -3.04073323, -2.93960679, -2.8374757 , -2.73383618,
                -2.62924095, -2.52460625, -2.4202569 , -2.31670802, -2.21446045,
                -2.11413251, -2.01592277, -1.91942015, -1.82404079, -1.72936016,
                -1.63504477, -1.54068099, -1.44614228, -1.35111522, -1.25545967,
                -1.1584824 , -1.05960441, -0.95915098, -0.857787  , -0.75612655,
                -0.65445595, -0.55314308, -0.4528646 , -0.35377945, -0.25525444,
                -0.15636577, -0.05703139,  0.04172648,  0.1402326 ,  0.23914631,
                0.33925881,  0.44104367,  0.54376613,  0.64655917,  0.74902971,
                0.85067225,  0.95110942,  1.05007209,  1.14770768,  1.24436454,
                1.34029237,  1.43574434,  1.53106946,  1.62645866,  1.72232576,
                1.81873259,  1.91608675,  2.01529341,  2.11651757,  2.21904917,
                2.32226389,  2.42593794,  2.52992355,  2.6335252 ,  2.73608768,
                2.83758924,  2.93866922,  3.04016287,  3.14159265])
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
        # elif '6A' in inverter:
        #             # -- Output sensor LUT, x axis --
        #     cal_dict = {
        #          # !!!!! Auto generated code start !!!!!!
        #         '6A': np.array(
        #              [-3.141593,0.000000,0.029756,0.059513,0.089269,0.119026,0.148782,0.178539,0.208295,0.238051,
        #               0.267808,0.297564,0.327321,0.357077,0.386834,0.416590,0.446346,0.476103,0.505859,0.535616,0.565372,
        #               0.595129,0.624885,0.654642,0.684398,0.714154,0.743911,0.773667,0.803424,0.833180,0.862937,0.892693,
        #               0.922449,0.952206,0.981962,1.011719,1.041475,1.071232,1.100988,1.130744,1.160501,1.190257,1.220014,
        #               1.249770,1.279527,1.309283,1.339039,1.368796,1.398552,1.428309,1.458065,1.487822,1.517578,1.547335,
        #               1.577091,1.606847,1.636604,1.666360,1.696117,1.725873,1.755630,1.785386,1.815142,3.141593]
        #             # [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
        #             ),
        #         # !!!!! Auto generated code end !!!!!!
        #             }                            
        #     offset = cal_dict.get(inverter, None)
        #     if offset is not None:
        #         top_list.append((8005, offset))
            
                
        #     # -- Output sensor LUT, y axis --
        #     cal_dict = {
        #         # !!!!! Auto generated code start !!!!!!
        #         '6A': np.array(
        #              [-3.141593,0.039566,0.065607,0.092083,0.120229,0.151338,0.185529,0.218677,0.248249,0.275276,
        #               0.301368,0.327282,0.353840,0.381716,0.412632,0.446997,0.479824,0.509058,0.536152,0.562402,0.588255,
        #               0.614819,0.642921,0.674183,0.708447,0.741184,0.770517,0.797436,0.823376,0.849268,0.875714,0.903437,
        #               0.933942,0.967608,0.999875,1.028537,1.055013,1.080585,1.105912,1.131784,1.159004,1.189182,1.222683,
        #               1.255789,1.285571,1.312917,1.339167,1.365145,1.391945,1.420127,1.451103,1.485817,1.519583,1.549405,
        #               1.576838,1.603588,1.630051,1.657076,1.685897,1.716297,1.746054,1.775810,1.805566,3.141593]
        #             # [-3.1416,-3.0419,-2.9421,-2.8424,-2.7427,-2.6429,-2.5432,-2.4435,-2.3437,-2.244,-2.1443,-2.0445,-1.9448,-1.8451,-1.7453,-1.6456,-1.5459,-1.4461,-1.3464,-1.2467,-1.1469,-1.0472,-0.9475,-0.8477,-0.748,-0.6483,-0.5485,-0.4488,-0.3491,-0.2493,-0.1496,-0.0499,0.0499,0.1496,0.2493,0.3491,0.4488,0.5485,0.6483,0.748,0.8477,0.9475,1.0472,1.1469,1.2467,1.3464,1.4461,1.5459,1.6456,1.7453,1.8451,1.9448,2.0445,2.1443,2.244,2.3437,2.4435,2.5432,2.6429,2.7427,2.8424,2.9421,3.0419,3.1416]
        #             ),
        #         # !!!!! Auto generated code end !!!!!!
        #             }                            
        #     offset = cal_dict.get(inverter, None)
        #     if offset is not None:
        #         top_list.append((8006, offset))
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
