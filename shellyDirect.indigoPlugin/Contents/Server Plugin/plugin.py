#! /usr/bin/env python
# -*- coding: utf-8 -*-
####################
# shelly Plugin
# Developed by Karl Wachs
# karlwachs@me.com

import os
import sys
import subprocess
import pwd
import datetime
import time
import json
import statsSqlIgnore	# option: statistics states into the SQL logger or not
import deviceTags	# Indigo 2026.1 device tags: every device of the plugin gets the tag of the plugin, color from the plugin config
import copy
import math
import re
import socket
import threading
import codecs
import struct
import base64
import hashlib
import random
import xml.etree.ElementTree as ElementTree

try:
	import queue as Queue
except:
	import Queue
import logging
import urllib
import requests
try:
	from urllib.parse import quote as urlQuote
	from urllib.parse import unquote_plus as urlUnquote
except:
	from urllib import quote as urlQuote
	from urllib import unquote_plus as urlUnquote

import traceback

# minimal MQTT broker, ships with the plugin, nothing to install. gen2 shelly devices connect to it and publish their status
try:
	import miniMqttBroker
except:
	miniMqttBroker = None


#import pydevd_pycharm
#pydevd_pycharm.settrace('localhost', port=5678, stdoutToServer=True, stderrToServer=True)


try:
	# noinspection PyUnresolvedReferences
	import indigo
except ImportError:
	pass
################################################################################
##########  Static parameters, not changed in pgm
################################################################################

##


######### set new  pluginconfig defaults
# this needs to be updated for each new property added to pluginprops.
# indigo ignores the defaults of new properties after first load of the plugin
kDefaultPluginPrefs = {
				"indigoFolderName":			"Shelly",
				"IndigoServerIPNumber":		"192.168.1.x",
				"portOfIndigoServer":		"9780",
				"userIDOfShellyDevices":	"",
				"passwordOfShellyDevices":	"",
				"portOfShellyDevices":		"80",
				"sensorApiVersion":			"2",
				"tempUnits":				"C",
				"tempDigits":				"1",
				"energyDigits":				"1",
				"powerDigits":				"1",
				"statsDefault_Temperature":	True, "statsDefault_Humidity":True, "statsDefault_Pressure":True, "statsDefault_Gas_concentration":True, "statsDefault_lux":True,
				"statsDefault_power":		False, "statsDefault_current":False, "statsDefault_voltage":False, "statsDefault_energyToday":False, "statsDefault_energy15":False,
				"voltageDigits":			"1",
				"currentDigits":			"1",
				"unfiCurl":					"/usr/bin/curl",
				"SQLLoggingEnable":			"on-on",
				"logStateChanges":			"no",
				"gen2SubscribeWs":			"on",
				"gen2WsMinUpdateSeconds":	"2",
				"analogChangePercent":		"3",
				"gen2MqttBroker":			"off",
				"gen2MqttPort":				"1883",
				"gen2MqttUser":				"",
				"gen2MqttPassword":			"",
				"autoPushMqttNew":			"gen2",
				"debugSetupDevices":		False,
				"debugHTTPlistener":		False,
				"debugPolling":				False,
				"debugPing":				False,
				"debugActions":				False,
				"debugSQLSuppresslog":		False,
				"debugSpecial":				False,
				"debugWebSocket":			False,
				"debugMQTT":				False,
				"debugall":					False,
				"logFileActive2":			"standard"
				}



## which child type
_externalSensorDevTypes			= ["ext_temperature","ext_humidity"]
_childDevTypes					= {	"ext_temperature":{			"state":"Temperature",	"dataKey":"tC",	"nameExt":"_ext_Temp_"},
									"ext_humidity":{			"state":"Humidity",		"dataKey":"hum","nameExt":"_ext_hum_"},
									"shellyht-child":{			"state":"Humidity",		"dataKey":"hum","nameExt":"_hum_"},
									"shellyflood-child":{		"state":"",				"dataKey":"",	"nameExt":"_temp_"},
									"shellyswitch25-child":{	"state":"",				"dataKey":"",	"nameExt":"_relay-2"},
									"shellyix3-child":{			"state":"",				"dataKey":"",	"nameExt":"_input-2"},
									"shelly4pro-child":{		"state":"",				"dataKey":"",	"nameExt":"_relay-2"},
									"shellytrv-child":{			"state":"",				"dataKey":"",	"nameExt":""},
									"shellyem-child":{			"state":"",				"dataKey":"",	"nameExt":"_EM"},
									"shellyem3-child":{			"state":"",				"dataKey":"",	"nameExt":"_EM"},
									"shellypro3em-child":{		"state":"",				"dataKey":"",	"nameExt":"_EM"},
									"shellyplusht-child":{		"state":"Humidity",		"dataKey":"hum","nameExt":"_hum_"},
									"shellygen2switch-child":{	"state":"",				"dataKey":"",	"nameExt":"_relay-2"},
									"shellygen2cover-child":{	"state":"",				"dataKey":"",	"nameExt":"_cover-2"},
									"shellygen2light-child":{	"state":"",				"dataKey":"",	"nameExt":"_light-2"},
									"shellygen2input-child":{	"state":"",				"dataKey":"",	"nameExt":"_input-2"}
								}
# gen1 models that talk the same api as a model we have a device type for (hostname prefix --> device type)
_gen1TypeAlias					= {	"shellyplug-u1":	"shellyplug-s",			# plug us
									"shellyplug-e":		"shellyplug",			# plug e
									"shellycolorbulb":	"shellybulb",			# duo rgbw / color bulb
									"shellymotion2":	"shellymotionsensor",	# motion 2
									"shellyswitch":		"shellyswitch25",		# shelly 2 (the first one)
									"shellyuni":		"shellyswitch25",		# uni: 2 relays, 2 inputs, ext sensors
									"shellydw2":		"shellydw",
									"shellybutton2":	"shellybutton1"}
_relayDevices					= ["shelly1","shelly1l","shelly1pm","shellyswitch25","shellyswitch25-child","shellyem","shelly4pro","shelly4pro-child","shellyplug","shellyplug-s"]

#http//ip:port/settings/?commands=
#eg: http//ip:port/settings/?external_power=1000
			   # key from props									comand to be send							looking for string to come back
_settingCmds ={
			### emeter settings
			 "SENDTOSHELLYDEVICE-emeter_0_ctraf_type":			["settings/meter/0?ctraf_type",				"ctraf_type"],
			 "SENDTOSHELLYDEVICE-emeter_1_ctraf_type":			["settings/meter/1?ctraf_type",				"ctraf_type"],
			 "SENDTOSHELLYDEVICE-emeter_2_ctraf_type":			["settings/meter/2?ctraf_type",				"ctraf_type"],
			 "SENDTOSHELLYDEVICE-emeter_3_ctraf_type":			["settings/meter/3?ctraf_type",				"ctraf_type"],
			 "SENDTOSHELLYDEVICE-emeter_4_ctraf_type":			["settings/meter/4?ctraf_type",				"ctraf_type"],
			 "SENDTOSHELLYDEVICE-emeter_5_ctraf_type":			["settings/meter/5?ctraf_type",				"ctraf_type"],
### roller settings
			 "SENDTOSHELLYDEVICE-roller_mode":					["settings?mode=",							"mode"],
			 "SENDTOSHELLYDEVICE-roller_0_maxtime":				["roller/0?maxtime=",						"maxtime"],
			 "SENDTOSHELLYDEVICE-roller_0_maxtime_open":		["roller/0?maxtime_open=",					"maxtime_open"],
			 "SENDTOSHELLYDEVICE-roller_0_maxtime_close":		["roller/0?maxtime_close=",					"maxtime_close"],
			 "SENDTOSHELLYDEVICE-roller_0_default_state":		["roller/0?default_state=",					"default_state"],
			 "SENDTOSHELLYDEVICE-roller_0_swap":				["roller/0?swap=",							"swap"],
			 "SENDTOSHELLYDEVICE-roller_0_swap_inputs":			["roller/0?swap_inputs=",					"swap_inputs"],
			 "SENDTOSHELLYDEVICE-roller_0_input_mode":			["roller/0?input_modee=",					"input_mode"],
			 "SENDTOSHELLYDEVICE-roller_0_btn_type":			["roller/0?btn_typee=",						"btn_type"],
			 "SENDTOSHELLYDEVICE-roller_0_btn_reverse":			["roller/0?btn_reverse=",					"btn_reverse"],
			 "SENDTOSHELLYDEVICE-roller_0_obstacle_mode":		["roller/0?obstacle_mode=",					"obstacle_mode"],
			 "SENDTOSHELLYDEVICE-roller_0_obstacle_action":		["roller/0?obstacle_action=",				"obstacle_action"],
			 "SENDTOSHELLYDEVICE-roller_0_off_power":			["roller/0?off_power=",						"off_power"],
			 "SENDTOSHELLYDEVICE-roller_0_positioning":			["roller/0?positioning=",					"positioning"],
			 "SENDTOSHELLYDEVICE-roller_0_obstacle_power":		["roller/0?obstacle_powere=",				"obstacle_power"],
			 "SENDTOSHELLYDEVICE-roller_0_obstacle_delay":		["roller/0?obstacle_delay=",				"obstacle_delay"],
			 "SENDTOSHELLYDEVICE-roller_0_safety_mode":			["roller/0?safety_mode=",					"safety_mode"],
			 "SENDTOSHELLYDEVICE-roller_0_safety_action":		["roller/0?safety_action=",					"safety_action"],
			 "SENDTOSHELLYDEVICE-roller_0_safety_allowed_on_trigger": ["roller/0?safety_allowed_on_trigger=","safety_allowed_on_trigger"],
			### relay settings
			 "SENDTOSHELLYDEVICE-relay_0_max_power":			["settings/relay/0?max_power=",				"max_power"],
			 "SENDTOSHELLYDEVICE-relay_1_max_power":			["settings/relay/1?max_power=",				"max_power"],
			 "SENDTOSHELLYDEVICE-relay_2_max_power":			["settings/relay/2?max_power=",				"max_power"],
			 "SENDTOSHELLYDEVICE-relay_3_max_power":			["settings/relay/3?max_power=",				"max_power"],
			 "SENDTOSHELLYDEVICE-relay_4_max_power":			["settings/relay/4?max_power=",				"max_power"],
			 "SENDTOSHELLYDEVICE-relay_5_max_power":			["settings/relay/5?max_power=",				"max_power"],
			 "SENDTOSHELLYDEVICE-relay_0_default_state":		["settings/relay/0?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-relay_1_default_state":		["settings/relay/1?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-relay_2_default_state":		["settings/relay/2?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-relay_3_default_state":		["settings/relay/3?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-relay_4_default_state":		["settings/relay/4?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-relay_5_default_state":		["settings/relay/5?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-relay_0_btn_type":				["settings/relay/0?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-relay_1_btn_type":				["settings/relay/1?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-relay_2_btn_type":				["settings/relay/2?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-relay_3_btn_type":				["settings/relay/3?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-relay_4_btn_type":				["settings/relay/4?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-relay_5_btn_type":				["settings/relay/5?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-relay_0_btn_reverse":			["settings/relay/0?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-relay_1_btn_reverse":			["settings/relay/1?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-relay_2_btn_reverse":			["settings/relay/2?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-relay_3_btn_reverse":			["settings/relay/3?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-relay_4_btn_reverse":			["settings/relay/4?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-relay_5_btn_reverse":			["settings/relay/5?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-relay_0_name":					["settings/relay/0?name=",					"name"],
			 "SENDTOSHELLYDEVICE-relay_1_name":					["settings/relay/1?name=",					"name"],
			 "SENDTOSHELLYDEVICE-relay_2_name":					["settings/relay/2?name=",					"name"],
			 "SENDTOSHELLYDEVICE-relay_3_name":					["settings/relay/3?name=",					"name"],
			 "SENDTOSHELLYDEVICE-relay_4_name":					["settings/relay/4?name=",					"name"],
			 "SENDTOSHELLYDEVICE-relay_5_name":					["settings/relay/5?name=",					"name"],
			### light settings
			 "SENDTOSHELLYDEVICE-light_0_swap_inputs":			["settings/light/0?swap_inputs=",			"swap_inputs"],
			 "SENDTOSHELLYDEVICE-light_0_btn_reverse":			["settings/light/0?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-light_0_default_state":		["settings/light/0?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-light_0_name":					["settings/light/0?name=",					"name"],
			 "SENDTOSHELLYDEVICE-light_1_swap_inputs":			["settings/light/1?swap_inputs=",			"swap_inputs"],
			 "SENDTOSHELLYDEVICE-light_1_btn_reverse":			["settings/light/1?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-light_1_default_state":		["settings/light/1?default_state=",			"default_state"],
			 "SENDTOSHELLYDEVICE-light_1_name":					["settings/light/1?name=",					"name"],
			### button device
			 "SENDTOSHELLYDEVICE-input_0_btn_type":				["settings/input/0?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-input_0_btn_reverse":			["settings/input/0?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-input_1_btn_type":				["settings/input/1?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-input_1_btn_reverse":			["settings/input/1?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-input_2_btn_type":				["settings/input/2?btn_type=",				"btn_type"],
			 "SENDTOSHELLYDEVICE-input_2_btn_reverse":			["settings/input/2?btn_reverse=",			"btn_reverse"],
			 "SENDTOSHELLYDEVICE-longpush_duration_ms_min":		["settings/?longpush_duration_ms_min=",		"longpush_duration_ms"],
			 "SENDTOSHELLYDEVICE-longpush_duration_ms_max":		["settings/?longpush_duration_ms_max=",		"longpush_duration_ms"],
			 "SENDTOSHELLYDEVICE-multipush_time_between_pushes_ms_max": ["settings/?multipush_time_between_pushes_ms_max=", "multipush_time_between_pushes_ms"],
			### misc settings
			 "SENDTOSHELLYDEVICE-external_power":				["settings?external_power=",				"external_power"],
			 "SENDTOSHELLYDEVICE-temperature_offset":			["settings?temperature_offset=",			"temperature_offset"],
			 "SENDTOSHELLYDEVICE-humidity_offset":				["settings?humidity_offset=",				"humidity_offset"],
			 "SENDTOSHELLYDEVICE-temperature_threshold":		["settings?temperature_threshold=",			"temperature_threshold"],
			 "SENDTOSHELLYDEVICE-humidity_threshold":			["settings?humidity_threshold=",			"humidity_threshold"],
			 "SENDTOSHELLYDEVICE-temperature_units":			["settings?temperature_units=",				"temperature_unit"],  # sending temperature_units, receiving temperature_unit
			 "SENDTOSHELLYDEVICE-sleep_mode_period":			["settings?sleep_mode_period=",				"sleep_mode"],
			 "SENDTOSHELLYDEVICE-dark_threshold":				["settings?dark_threshold=",				"dark_threshold"],
			 "SENDTOSHELLYDEVICE-twilight_threshold":			["settings?twilight_threshold=",			"twilight_threshold"],
			 "SENDTOSHELLYDEVICE-tilt_enabled":					["settings?tilt_enabled=",					"tilt_enabled"],
			 "SENDTOSHELLYDEVICE-remain_awake":					["settings?remain_awake=",					"remain_awake"],
			 "SENDTOSHELLYDEVICE-vibration_enabled":			["settings?vibration_enabled=",				"vibration_enabled"],
			 "SENDTOSHELLYDEVICE-max_power":					["settings?max_power=",						"max_power"],
			 "SENDTOSHELLYDEVICE-longpush_time":				["settings?longpush_time=",					"longpush_time"],
			 "SENDTOSHELLYDEVICE-mode":							["settings?mode=",							"mode"],
			 "SENDTOSHELLYDEVICE-power":						["settings/power/0?power=",					"power"],
			 "SENDTOSHELLYDEVICE-led_status_disable":			["settings?led_status_disable=",			"led_status_disable"],
			 "SENDTOSHELLYDEVICE-led_power_disable":			["settings?led_power_disable=",				"led_power_disable"],
			 "SENDTOSHELLYDEVICE-fade_rate":					["settings?fade_rate=",						"fade_rate"],
			 "SENDTOSHELLYDEVICE-transition":					["settings?transition=",					"transition"],
			 "SENDTOSHELLYDEVICE-min_brightness":				["settings?min_brightness=",				"min_brightness"],
			 "SENDTOSHELLYDEVICE-ext_sensors_temperature_unit":	["settings?ext_sensors_temperature_unit=",	"temperature_unit"],
			 "SENDTOSHELLYDEVICE-nightMode_enable":				["settings/night_mode?enabled=",			"night_mode"],
			 "SENDTOSHELLYDEVICE-nightMode_start_time":			["settings/night_mode?start_time=",			"start_time"],
			 "SENDTOSHELLYDEVICE-nightMode_end_time":			["settings/night_mode?end_time=",			"end_time"],
			 "SENDTOSHELLYDEVICE-brightness":					["settings/night_mode?brightness=",			"brightness"],
			 "SENDTOSHELLYDEVICE-pulse_mode":					["settings?pulse_mode=",					"pulse_mode"],
			 "SENDTOSHELLYDEVICE-set_volume":					["settings?set_volume=",					"set_volume"]
	}

_alarmStates= ["none","mild","high","unknown","test"]
## these are the properties of the shelly devices

out_on_url = {"out_on_url":"onOffState=1"}
_emptyProps = {	# switches
				"shellyplug-s":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"", "pollingFrequency":-1, "automaticPollingFrequency":100, "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":   {
										"2":{
												"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"action=button", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{
												"settings/relay/0?":							{"btn_on_url":"action=button", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":["ext_temperature","ext_humidity"],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellyplug":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"", "pollingFrequency":-1, "automaticPollingFrequency":100, "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":   {
										"2":{
												"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"action=button",  "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{
												"settings/relay/0?":							{"btn_on_url":"action=button",  "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":["ext_temperature","ext_humidity"],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shelly":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":False, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"", "pollingFrequency":-1, "automaticPollingFrequency":100, "expirationSeconds":57600},
						"action_url":   {
										"2":{
												"settings/actions?enabled=true&index=0&name=":	{"shortpush_url":"button=S", "double_shortpush_url":"button=SS", "triple_shortpush_url":"button=SSS", "longpush_url":"button=L"}
											},
										"1":{
												"settings/input/0?":							{"shortpush_url":"button=S", "double_shortpush_url":"button=SS", "triple_shortpush_url":"button=SSS", "longpush_url":"button=L"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[]
						},

				# ok
				"shelly1":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"", "pollingFrequency":-1, "automaticPollingFrequency":100, "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"input=on", "btn_off_url":"input=off", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0", "longpush_url":"input=long", "shortpush_url":"input=short"}
											},
										"1":{
											"settings/relay/0?":							{"btn_on_url":"input=on", "btn_off_url":"input=off", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0", "longpush_url":"input=long", "shortpush_url":"input=short"}
											}
										},
						"childTypes_Sensors":["ext_temperature","ext_humidity"],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},


				"shelly1pm":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"childTypes_SplitDevices":["ext_temperature","ext_humidity"],
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"input=on", "btn_off_url":"input=off", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0", "longpush_url":"input=long", "shortpush_url":"input=short"}
											},
										"1":{
											"settings/relay/0?":							{"btn_on_url":"input=on", "btn_off_url":"input=off", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0", "longpush_url":"input=long", "shortpush_url":"input=short"}
											}
										},
						"childTypes_Sensors":["ext_temperature","ext_humidity"],
						"tempUnits":"C"
						},

				"shelly1l":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"childTypes_SplitDevices":["ext_temperature","ext_humidity"],
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn1_on_url":"input_1=on", "btn1_off_url":"input_1=off", "btn1_longpush_url":"input_1=long", "btn1_shortpush_url":"input_1=short",
																							 "btn2_on_url":"input_2=on", "btn2_off_url":"input_2=off", "btn2_longpush_url":"input_2=long", "btn2_shortpush_url":"input_2=short",
																							 "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{}
										},
						"childTypes_Sensors":["ext_temperature","ext_humidity"],
						"tempUnits":"C"
						},


				# ok
			 	"shellyswitch25-roller":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180, "mode":"roller"},
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?","roller":"roller/0?"},
																					  ### roller actions  "roller/0?go=" / "roller/0?roller_pos=" / "roller/0?duration=" / "roller/0?offset="
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"roller_open_url":"state=open", "roller_close_url":"state=close", "roller_stop_url":"state=stop"}
											},
										"1":{
												"settings/roller/0?":						{"roller_open_url":"state=open", "roller_close_url":"state=close", "roller_stop_url":"state=stop"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# ok
			 	"shellyswitch25":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180, "mode":"relay"},
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?","roller":"roller/0?"},
																					  ### roller actions  "roller/0?go=" / "roller/0?roller_pos=" / "roller/0?duration=" / "roller/0?offset="
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"input=on", "btn_off_url":"input=off", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0", "longpush_url":"input=long", "shortpush_url":"input=short",
																						  	"roller_open_url":"state=open", "roller_close_url":"state=close", "roller_stop_url":"state=stop"},
											"settings/actions?enabled=true&index=1&name=":	{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off", "out_on_url":"onOffState_1=1", "out_off_url":"onOffState_1=0", "longpush_url":"input_1=long", "shortpush_url":"input_1=short"}
											},
										"1":{
											"settings/relay/0?":{"btn_on_url":"input=on", "btn_off_url":"input=off", "out_on_url":"onOffState=1", "out_off_url":"onOffState=0", "longpush_url":"input=long", "shortpush_url":"input=short"},
											"settings/relay/1?":{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off", "out_on_url":"onOffState_1=1", "out_off_url":"onOffState_1=0", "longpush_url":"input_1=long", "shortpush_url":"input_1=short"},
											"settings/roller/0?":{"roller_open_url":"state=open", "roller_close_url":"state=close", "roller_stop_url":"state=stop"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyswitch25-child"],
						"tempUnits":"C"
						},

			 	"shellyswitch25-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?","roller":{"0":"roller/0?","1":"roller/1?"}},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"input=on",   "btn_off_url":"input=off",   "out_on_url":"onOffState=1",   "out_off_url":"onOffState=0",   "longpush_url":"input=long",   "shortpush_url":"input=short"},
											"settings/actions?enabled=true&index=1&name=":	{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off", "out_on_url":"onOffState_1=1", "out_off_url":"onOffState_1=0", "longpush_url":"input_1=long", "shortpush_url":"input_1=short"}
											},
										"1":{
											"settings/relay/0?":							{"btn_on_url":"input=on",   "btn_off_url":"input=off",   "out_on_url":"onOffState=1",   "out_off_url":"onOffState=0",   "longpush_url":"input=long",   "shortpush_url":"input=short"},
											"settings/relay/1?":							{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off", "out_on_url":"onOffState_1=1", "out_off_url":"onOffState_1=0", "longpush_url":"input_1=long", "shortpush_url":"input_1=short"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

			 	"shellybutton1":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False, "AllowSensorValueChange":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":57600, "SupportsBatteryLevel":True, "displaySelect":"event_cnt"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"shortpush_url":"input=short", "double_shortpush_url":"input=short_double", "triple_shortpush_url":"input=short_triple", "longpush_url":"input=long"}
											},
										"1":{
											"settings/input/0?":							{"shortpush_url":"input=short", "double_shortpush_url":"input=short_double", "triple_shortpush_url":"input=short_triple", "longpush_url":"input=long"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[]
						},

			 	"shellyix3":{"props":{"isShellyDevice":True, "usesInputForOnOff":True, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180, "displaySelect":"event_cnt"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"input=on",   "btn_off_url":"input=off",   "shortpush_url":"input=short",   "double_shortpush_url":"input=short_double",   "triple_shortpush_url":"input=short_triple",   "longpush_url":"input=long",   "shortpush_longpush_url":"input=short_long",   "longpush_shortpush_url":"input=long_short"},
											"settings/actions?enabled=true&index=1&name=": 	{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off", "shortpush_url":"input_1=short", "double_shortpush_url":"input_1=short_double", "triple_shortpush_url":"input_1=short_triple", "longpush_url":"input_1=long", "shortpush_longpush_url":"input_1=short_long", "longpush_shortpush_url":"input_1=long_short"},
											"settings/actions?enabled=true&index=2&name=": 	{"btn_on_url":"input_2=on", "btn_off_url":"input_2=off", "shortpush_url":"input_2=short", "double_shortpush_url":"input_2=short_double", "triple_shortpush_url":"input_2=short_triple", "longpush_url":"input_2=long", "shortpush_longpush_url":"input_2=short_long", "longpush_shortpush_url":"input_2=long_short"}
											},
										"1":{
											"settings/input/0?":							{"btn_on_url":"input=on",   "btn_off_url":"input=off",   "shortpush_url":"input=short",   "double_shortpush_url":"input=short_double",   "triple_shortpush_url":"input=short_triple",   "longpush_url":"input=long",   "shortpush_longpush_url":"input=short_long",   "longpush_shortpush_url":"input=long_short"},
											"settings/input/1?":							{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off", "shortpush_url":"input_1=short", "double_shortpush_url":"input_1=short_double", "triple_shortpush_url":"input_1=short_triple", "longpush_url":"input_1=long", "shortpush_longpush_url":"input_1=short_long", "longpush_shortpush_url":"input_1=long_short"},
											"settings/input/2?":							{"btn_on_url":"input_2=on", "btn_off_url":"input_2=off", "shortpush_url":"input_2=short", "double_shortpush_url":"input_2=short_double", "triple_shortpush_url":"input_2=short_triple", "longpush_url":"input_2=long", "shortpush_longpush_url":"input_2=short_long", "longpush_shortpush_url":"input_2=long_short"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyix3-child","shellyix3-child"]
						},

			 	"shellyix3-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":True, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180, "displaySelect":"event_cnt"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"btn_on_url":"input=on", "btn_off_url":"input=off","shortpush_url":"input=short", "double_shortpush_url":"input=short_double", "triple_shortpush_url":"input=short_triple", "longpush_url":"input=long","shortpush_longpush_url":"input=short_long","longpush_shortpush_url":"input=long_short"},
											"settings/actions?enabled=true&index=1&name=": 	{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off","shortpush_url":"input_1=short", "double_shortpush_url":"input_1=short_double", "triple_shortpush_url":"input_1=short_triple", "longpush_url":"input_1=long","shortpush_longpush_url":"input_1=short_long","longpush_shortpush_url":"input_1=long_short"},
											"settings/actions?enabled=true&index=2&name=": 	{"btn_on_url":"input_2=on", "btn_off_url":"input_2=off","shortpush_url":"input_2=short", "double_shortpush_url":"input_2=short_double", "triple_shortpush_url":"input_2=short_triple", "longpush_url":"input_2=long","shortpush_longpush_url":"input_2=short_long","longpush_shortpush_url":"input_2=long_short"}
											},
										"1":{
											"settings/input/0?":							{"btn_on_url":"input=on", "btn_off_url":"input=off","shortpush_url":"input=short", "double_shortpush_url":"input=short_double", "triple_shortpush_url":"input=short_triple", "longpush_url":"input=long","shortpush_longpush_url":"input=short_long","longpush_shortpush_url":"input=long_short"},
											"settings/input/1?":							{"btn_on_url":"input_1=on", "btn_off_url":"input_1=off","shortpush_url":"input_1=short", "double_shortpush_url":"input_1=short_double", "triple_shortpush_url":"input_1=short_triple", "longpush_url":"input_1=long","shortpush_longpush_url":"input_1=short_long","longpush_shortpush_url":"input_1=long_short"},
											"settings/input/2?":							{"btn_on_url":"input_2=on", "btn_off_url":"input_2=off","shortpush_url":"input_2=short", "double_shortpush_url":"input_2=short_double", "triple_shortpush_url":"input_2=short_triple", "longpush_url":"input_2=long","shortpush_longpush_url":"input_2=short_long","longpush_shortpush_url":"input_2=long_short"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[]
						},


			 	"shelly4pro":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?","2":"relay/2?","3":"relay/3?"},
						"action_url":   {
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shelly4pro-child","shelly4pro-child","shelly4pro-child"],
						"tempUnits":"C"
						},

			 	"shelly4pro-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?","2":"relay/2?","3":"relay/3?"},
						"action_url":	{
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellyem":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{
											"settings/relay/0?":							{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyem-child","shellyem-child"],
						"tempUnits":"C"
						},

				"shellyem-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180,"displaySelect":"power"},
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":	{
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellyem3":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180 },
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{
											"settings/relay/0?":							{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyem3-child","shellyem3-child","shellyem3-child"],
						"tempUnits":"C"
						},

				"shellyem3-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":100,  "expirationSeconds":180,"displaySelect":"power"},
						"setPageActionPageOnShellyDev":{"0":"relay/0?","1":"relay/1?"},
						"action_url":	{
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2 (RPC) devices, "gen":2 switches polling to rpc/ pages and enables the websocket subscription
				# energy meters: pro 3em (v2, 120A or 400A), 3em-63 gen3, em gen3, pro em-50. parent has the totals,
				# children are phase A/B/C (em:0, triphase) or one per channel em1:n (monophase, em gen3, pro em). type id kept as shellypro3em
				"shellypro3em":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180,"displaySelect":"power"},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellypro3em-child","shellypro3em-child","shellypro3em-child"],
						"tempUnits":"C"
						},

				"shellypro3em-child":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180,"displaySelect":"power"},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# plus h&t: battery device, sleeps most of the time, wakes on change / periodically. best fed by mqtt (or its websocket while awake)
				# temperature on parent, humidity on child, like the gen1 shellyht
				"shellyplusht":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":300,  "expirationSeconds":50400,"displaySelect":"Temperature","SupportsBatteryLevel":True},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyplusht-child"],
						"tempUnits":"C"
						},

				"shellyplusht-child":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":300,  "expirationSeconds":50400,"displaySelect":"Humidity","SupportsBatteryLevel":True},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2/gen3 relays and plugs (plus 1pm, plus plug s, 1pm gen3, pro 4pm ..): parent = switch:0, child n = switch:n
				"shellygen2switch":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],	# set from the number of switch:n in the status, see gen2ChildList
						"tempUnits":"C"
						},

				"shellygen2switch-child":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ covers / rollers (plus 2pm cover mode, pro dual cover ..): parent = cover:0, child n = cover:n. brightness = position 0 closed .. 100 open
				"shellygen2cover":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],	# set from the number of cover:n in the status, see gen2ChildList
						"tempUnits":"C"
						},

				"shellygen2cover-child":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ dimmers (plus wall dimmer, dimmer gen3, pro dimmer, rgbw pm in light mode ..): parent = light:0, child n = light:n
				"shellygen2light":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],	# set from the number of light:n in the status
						"tempUnits":"C"
						},

				"shellygen2light-child":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ color lights (plus rgbw pm in rgb or rgbw mode ..): rgb:0 or rgbw:0
				"shellygen2rgbw":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":True, "SupportsRGB":True, "SupportsWhite":True, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":True, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ input only devices (plus i4, i4 gen3 ..): parent = input:0, child n = input:n, button events in lastEvent
				"shellygen2input":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],	# set from the number of input:n in the status
						"tempUnits":"C"
						},

				"shellygen2input-child":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ power meter only (plus pm mini, pm mini gen3 ..): pm1:0
				"shellygen2pm":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180,"displaySelect":"power" },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ battery alarm sensors (plus smoke, flood gen4 ..): smoke:0 or flood:0, sleep most of the time
				"shellygen2alarm":{"gen":2, "props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":300,  "expirationSeconds":50400,"SupportsBatteryLevel":True },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen2+ mmwave presence sensor (presence gen4): presence + presencezone:200.., illuminance:0. zones are dynamic components, not in Shelly.GetStatus
				"shellygen2presence":{"gen":2, "gen2StatusMethod":"Shelly.GetComponents",
						# actions (webhooks) on the device that call the plugin http listener: [event, component, url query]. ${ev.x} is filled in by the device
						"gen2Webhooks":[["presencezone.presence", "presencezone", "presence=${ev.value}"],
										["presencezone.counter",  "presencezone", "numObjects=${ev.num_objects}"],
										["illuminance.change",    "illuminance",  "illumination=${ev.illumination}"]],
						"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180, "positionUpdateSeconds":"10", "regularUpdateSeconds":"60" },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# gen4 EV wall charger (TopAC 22kW, id evpc02-..): service:0 + virtual components boolean:200 start charging, enum:200 charger state,
				# number:200 current limit (A), number:201 session energy (kWh), number:202 session duration (min), object:200 phase a/b/c + totals. virtual components are not in Shelly.GetStatus
				"shellyevcharger":{"gen":2, "gen2StatusMethod":"Shelly.GetComponents",
						"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":True, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180 },
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# thermostat like dimmer
				"shellytrv":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180,"SupportsBatteryLevel":True,
						"SupportsHvacFanMode":False, "SupportsCoolSetpoint":False, "SupportsHeatSetpoint":True, "NumHumidityInputs":0, "NumTemperatureInputs":1},
						"setPageActionPageOnShellyDev":{},
						"action_url":   {
										"2":{ "settings/actions?enabled=true&index=0&name=":	{"valve_open":"valveState=open", "valve_close":"valveState=closed"} },
										"1":{}
										},
						"action_urlPrefix":{"1":"", "2":"&urls[0][url]"},	# trv fw ignores urls[]=
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellytrv-child"],
						"tempUnits":"C"
						},
				# dimmers
				"shellytrv-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180},
						"rgbLimits":[0,255],
						"setPageActionPageOnShellyDev":{"pos":"thermostats/0/?pos="},
						"action_url":   {
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},


				# dimmers
				"shellydimmer":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180},
						"rgbLimits":[0,255],
						"setPageActionPageOnShellyDev":{"white":"light/0?"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{
												"btn1_on_url":"input_0=on", "btn1_off_url":"input_0=off", "btn1_longpush_url":"input_0=long", "btn1_shortpush_url":"input_0=short",
												"btn2_on_url":"input_1=on", "btn2_off_url":"input_1=off", "btn2_longpush_url":"input_1=long", "btn2_shortpush_url":"input_1=short",
												"out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{"settings/light/0?":							{
												"btn1_on_url":"input_0=on", "btn1_off_url":"input_0=off", "btn1_longpush_url":"input_0=long", "btn1_shortpush_url":"input_0=short",
												"btn2_on_url":"input_1=on", "btn2_off_url":"input_1=off", "btn2_longpush_url":"input_1=long", "btn2_shortpush_url":"input_1=short",
												"out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellydimmer2":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180},
						"rgbLimits":[0,255],
						"setPageActionPageOnShellyDev":{"white":"light/0?"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{
												"btn1_on_url":"input_0=on", "btn1_off_url":"input_0=off", "btn1_longpush_url":"input_0=long", "btn1_shortpush_url":"input_0=short",
												"btn2_on_url":"input_1=on", "btn2_off_url":"input_1=off", "btn2_longpush_url":"input_1=long", "btn2_shortpush_url":"input_1=short",
												"out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{"settings/light/0?":							{
												"btn1_on_url":"input_0=on", "btn1_off_url":"input_0=off", "btn1_longpush_url":"input_0=long", "btn1_shortpush_url":"input_0=short",
												"btn2_on_url":"input_1=on", "btn2_off_url":"input_1=off", "btn2_longpush_url":"input_1=long", "btn2_shortpush_url":"input_1=short",
												"out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},


				"ShellyBulbDuo":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":True, "SupportsRGB":False, "SupportsWhite":True, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180},
						"WhiteTemperatureMin":2700, "WhiteTemperatureMax":6500,
						"rgbLimits":[0,255],
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{
											"settings/light/0?":							{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"childTypes_Sensors":[],
						"setPageActionPageOnShellyDev":{"white":"light/0?"},
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellybulb":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":True, "SupportsRGB":True, "SupportsWhite":True, "SupportsWhiteTemperature":True, "SupportsRGBandWhiteSimultaneously":True, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180, "isRGBWDevice":True},
						"WhiteTemperatureMin":3000, "WhiteTemperatureMax":6500,
						"rgbLimits":[0,255],
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{
											"settings/light/0?":							{ "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											}
										},
						"setPageActionPageOnShellyDev":{"white":"light/0?","color":"light/0?"},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},


				"ShellyVintage":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":True, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180},
						"rgbLimits":[0,255],
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"out_on_url":"onOffState=1","out_off_url":"onOffState=0"}
											},
										"1":{
											"settings/light/0?":							{"out_on_url":"onOffState=1","out_off_url":"onOffState=0"}
											}
										},
						"setPageActionPageOnShellyDev":{"white":"light/0?","color":"light/0?"},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellyrgbw2":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":True, "SupportsRGB":True, "SupportsWhite":True, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":True, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":6,  "expirationSeconds":180, "isRGBWDevice":True},
						"rgbLimits":[0,255],
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{
												"btn_on_url":"input=on", "btn_off_url":"input=off", "btn_longpush_url":"input=long", "btn_shortpush_url":"input=short",  "out_on_url":"onOffState=1", "out_off_url":"onOffState=0"}
											},
										"1":{}
										},
						"setPageActionPageOnShellyDev":{"white":"white/0?","color":"color/0?"},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				# sensors
				"shellydw":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400,"displaySelect":"onOff","SupportsBatteryLevel":True  },
						"rgbLimits":[0,255],
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"close_url":"onOffState=0","open_url":"onOffState=1", "twilight_url":"action=twilightOpen", "dark_url":"action=darkOpen", "vibration_url":"action=vibration"}
											},
										"1":{
											"settings/?twilight_url":{"none":"action=twilightOpen"},"settings/?dark_url":{"none":"action=darkOpen"},"settings/?close_url":{"none":"action=close"},"settings/?vibration_url":{"none":"action=vibration"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellymotionsensor":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,  "SupportsBatteryLevel":True,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400},
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{ "motion_on":"motion=on",  "motion_off":"motion=off", "tamper_alarm_on":"tamper=on","tamper_alarm_off":"tamper=off", "motion_bright": "bright=on", "motion_twilight":"twilight=on", "motion_dark":"dark=on"}
											},
										"1":{
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},
				# ok


				"shellysmoke":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400,"displaySelect":"Temperature","SupportsBatteryLevel":True },
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{ "fire_detected_url":"smoke=on", "fire_gone_url":"smoke=off"}
											},
										"1":{
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},
				# ok
				"shellygas":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":50,  "expirationSeconds":180 ,"displaySelect":"Gas_concentration", "useAlarm":"10-600"},
						"setPageActionPageOnShellyDev":{"self_test":"self_test","mute":"mute","unmute":"unmute"},
						"action_url":   {
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"alarm_off_url":"alarm="+_alarmStates[0], "alarm_mild_url":"alarm="+_alarmStates[1], "alarm_heavy_url":"alarm="+_alarmStates[2]}
											},
										"1":{
												"settings/?":								{"alarm_off_url":"alarm="+_alarmStates[0], "alarm_mild_url":"alarm="+_alarmStates[1], "alarm_heavy_url":"alarm="+_alarmStates[2]}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[]
						},

				"shellyflood":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":True, "SupportsSensorValue":False, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400,"displaySelect":"Flood","SupportsBatteryLevel":True },
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"report_url":"data", "flood_detected_url":"flood=1", "flood_gone_url":"flood=0"}
											},
										"1":{
											"settings/?report_url":	{"none":"data"},"settings/?flood_detected_url":{"none":"?flood=1"},"settings/?flood_gone_url":{"none":"?flood=0"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyflood-child"],
						"tempUnits":"C"
						},

				# ok
				"shellyflood-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400,"displaySelect":"Temperature","SupportsBatteryLevel":True},
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"report_url":"data"}
											},
										"1":{
											"settings/?report_url":							{"none":"data"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"shellyht":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":True,"isChild":False,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400,"displaySelect":"Temperature","SupportsBatteryLevel":True},
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"report_url":"data"}
											},
										"1":{
											"settings/?report_url":							{"none":"data"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":["shellyht-child"],
						"tempUnits":"C"
						},

				"shellyht-child":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":50400,"displaySelect":"Humidity","SupportsBatteryLevel":True},
						"setPageActionPageOnShellyDev":{},
						"action_url":	{
										"2":{
											"settings/actions?enabled=true&index=0&name=":	{"report_url":"data"}
											},
										"1":{
											"settings/?report_url":							{"none":"data"}
											}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"ext_temperature":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180,"displaySelect":"Temperature"},
						"action_url":   {
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						},

				"ext_humidity":{"props":{"isShellyDevice":True, "usesInputForOnOff":False, "isRelay":False, "devNo":0, "SupportsOnState":False, "SupportsSensorValue":True, "SupportsStatusRequest":True, "AllowOnStateChange":False,
						"SupportsColor":False, "SupportsRGB":False, "SupportsWhite":False, "SupportsWhiteTemperature":False, "SupportsRGBandWhiteSimultaneously":False, "SupportsTwoWhiteLevels":False, "SupportsTwoWhiteLevelsSimultaneously":False,
						"parentIndigoId":0,"children":"{}","isParent":False,"isChild":True,"ipNumber":"", "MAC":"","pollingFrequency":-1, "automaticPollingFrequency":60,  "expirationSeconds":180,"displaySelect":"Humidity"},
						"action_url":   {
										"2":{},
										"1":{}
										},
						"childTypes_Sensors":[],
						"childTypes_SplitDevices":[],
						"tempUnits":"C"
						}
			}

_definedShellyDeviceswAction =[]
for kk in _emptyProps:
	if "action_url" in _emptyProps[kk]:
		if "2" in _emptyProps[kk]["action_url"]:
			if _emptyProps[kk]["action_url"]["2"] != {}:
				_definedShellyDeviceswAction.append(kk)


_hvacOpMode = {"xxx":0, "heat":1, "cool":2, "auto":3, "off":4 }

# device type that adds up power, current, energy states of other devices
_sumDevType		= "shellySumMeters"
_sumSlots		= 8
_sumForcedUpdate = 300  # secs, sum device is updated at least this often
_sumCategories	= {	"power":	{"default":"W",  "match":["power", "watt"],			"units":{"mW":0.001, "W":1., "kW":1000.}},
					"current":	{"default":"A",  "match":["current", "amp"],		"units":{"mA":0.001, "A":1.}},
					"energy":	{"default":"Wh", "match":["energy", "kwh", "wh"],	"units":{"Ws":1./3600., "Wh":1., "kWh":1000., "MWh":1000000.}} }
_sumUnitDecimals = {"mW":0, "W":1, "kW":3, "mA":0, "A":3, "Ws":0, "Wh":1, "kWh":3, "MWh":6}

#_definedShellyDeviceswAction	= ["shelly1","shelly1l","shelly1pm","shellyswitch25","shellyswitch25-roller","shellyem","shellydimmer","shellyflood","shellyht", "shellyem3","shellyplug","shellyplug-s","shelly4pro","shellydw","shellydw2","shellygas","shellybutton1","shellyix3"]

_urlPrefix			= {"1":"", "2":"&urls[]"}
_gen2Pages			= {"status":"rpc/Shelly.GetStatus", "settings":"rpc/Shelly.GetDeviceInfo"}
_gen2ComponentsPage	= 'rpc/Shelly.GetComponents?include=["status"]'
_wsGUID				= "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_statusActionPage	= {"1":"settings", "2":"settings/actions"}
####  "children":{devtypeOfChild:{n:devidOfchild,n2:devIdofChild2}}"
####     eg      {"ext_temperature":{"1":123456,"3":534212},"ext_humidity":{"1":43256,"3":3214789}"shellyswitch25":{"1":123456}}
####  currently only for ex_temperature and shellyswitch25 the second relay

_sqlLoggerIgnoreStates			= "sensorvalue_ui, updateReason, lastStatusChange, lastOnOffChange, displayStatus, lastMessageFromDevice, lastSuccessfullConfigPush"

# housekeeping states that change all the time: written not more often than this [secs], the first write and all other states are not limited
_stateMinWriteSeconds			= {"WiFi_rssi":300, "lastMessageFromDevice":60, "illumination":120, "zones":60, "numObjects":10}
# analog values: only written if changed by more than x% (plugin config analogChangePercent, voltage fixed 5%) AND more than this absolute value, or the last write is older than _analogRefreshSeconds
# absolute values are above the measured noise of a shelly pro em at low load (power +-0.3W, current +-0.002A, pf +-0.04, volt +-0.7), there x% would be smaller than the display resolution
_analogChangeMin				= {"power":1., "apparentPower":1., "current":0.01, "currentN":0.01, "powerFactor":0.05, "frequency":0.1, "voltage":1.}
_analogFixedPercent				= {"voltage":5.}
_analogRefreshSeconds			= 300
class _MissingChildDevice: # takes the place of a gen1 child device that was not created (option off in the parent device edit)
	id = 0; name = ""; deviceTypeId = ""; enabled = False; states = {}; pluginProps = {}
	def updateStateImageOnServer(self, image): return
	def updateStateOnServer(self, key, value, **kwargs): return
_missingChild					= _MissingChildDevice()
_noOnOffDevTypes				= ["shellyem-child", "shellyem3-child", "shellypro3em-child"] # meters without a relay: no on/off, the value is power
_onlineOnOffDevTypes			= ["shellypro3em"] # parent without a relay: on/off = device is online (off when expired), not power
_resetEnergyDevTypes			= ["shellyem", "shellyem-child", "shellyem3", "shellyem3-child", "shellypro3em", "shellypro3em-child"] # device edit: button reset energy counters
_gen1EmChannels					= {"shellyem":2, "shellyem3":3}
_gen2EvChargerIds				= ["evpc02"]	# shelly device id prefix of EV chargers (TopAC 22kW wall charger)
_evChargerStates				= {"charger_free":"free", "charger_insert":"car plugged in", "charger_free_fault":"free, fault", "charger_wait":"waiting", "charger_charging":"charging",
								   "charger_pause":"paused", "charger_end":"charging ended", "charger_fault":"FAULT"}
_gen2LiveSeconds				= 120# websocket / mqtt message within this time: the same event as action url (webhook) is ignored
_presenceMinMoveMeters			= 0.5 # position states: only written if a person moved more than this (measured spread of a person sitting: +-0.25m), or after _analogRefreshSeconds
# have their own states (onOffState, numObjects, illumination): no entry in action_from_device from websocket / mqtt events
_noActionFromDeviceComps		= ["presence", "presencezone", "illuminance"]

_debugAreas 					= ["SetupDevices","HTTPlistener","Polling","Ping","Actions","SQLSuppresslog","Special","WebSocket","MQTT","all"]

## this is devId --> ipnumber, copied to self.SHELLY[ip#] = copy.deepCopy(_emptyShelly)
_emptyShelly 					= { "ipNumber":"", "MAC":"", "lastCheck":0, "state":"", "reset":False, "lastActive":0, "queue":0, "deviceEnabled":False, "pollingFrequency":10,
									"defaultTask":"status",  "expirationSeconds":100, "lastMessageFromDevice":0,  "lastMessage-Http":"",  "lastMessage-settings":"", "lastMessage-status":"","lastSuccessfullConfigPush":{"started":time.time(),"finished":time.time()},
									"isChild":False,"isParent":True,"parentIndigoId":0,"children":{}, "lastAlarm":0, "devTypeId":"", "now":False,"tempUnits":"C","threadNumber":0,"getStatusDelay":True,
									"wsState":"", "wsConnected":False, "wsThreadNumber":0, "mqttConnected":False}


_GlobalConst_fillMinMaxStates 	= {"Temperature":1, "Pressure":1, "Humidity":0, "Gas_concentration":0, "lux":0, "power":"powerDigits", "current":"currentDigits", "voltage":"voltageDigits"} # sensor state: decimals of min / max / ave (number or plugin config digits)
_energyDayStates				= {"energy":"energy", "energyReturned":"energy returned"} # counters: consumption today / yesterday = increase of the counter since midnight
_energyDaySuffixes				= ["Today", "Yesterday", "TodayDate", "At0", "Reset"] # At0 = switchpoints (counter at the start of day / week / month / year, json, like homematic), Reset = date of the last counter reset
_energyStringSuffixes			= ["TodayDate", "At0", "Reset"]
_energy15Suffixes				= ["Last15Min"]
_energyDaysBack					= ["Yesterday", "Day_2", "Day_3", "Day_4", "Day_5", "Day_6"] # energy used 1 .. 6 days ago
_energyPeriods					= ["Week", "Month", "Year"]
_energyAt0Keys					= ["day", "week", "month", "year"]
_energyHistSuffixes				= ["Day_2", "Day_3", "Day_4", "Day_5", "Day_6", "ThisWeek", "LastWeek", "ThisMonth", "LastMonth", "ThisYear", "LastYear"]
_energyInterval					= 900 # secs: energy used per quarter hour (:00 :15 :30 :45)
_minMaxNoMin					= ["power"] # power: only max and average (min is mostly 0)
_minMaxDefaultOff				= ["power", "current", "voltage"] # energy meter values: daily statistics only when switched on (many devices have them)
_statsTypes						= [("Temperature", True), ("Humidity", True), ("Pressure", True), ("Gas_concentration", True), ("lux", True),
									("power", False), ("current", False), ("voltage", False), ("energyToday", False), ("energy15", False), ("energyHistory", False)] # plugin config "statsDefault_<type>", initial value
_minMaxLabels					= {"Temperature":"temperature", "Pressure":"pressure", "Humidity":"humidity", "Gas_concentration":"gas concentration", "lux":"lux", "power":"power", "current":"current", "voltage":"voltage"}
_minMaxSuffixes					= ["MinToday", "MinTodayAt", "MaxToday", "MaxTodayAt", "AveToday", "MinYesterday", "MinYesterdayAt", "MaxYesterday", "MaxYesterdayAt", "AveYesterday"]
_defaultDateStampFormat			= "%Y-%m-%d %H:%M:%S"

################################################################################
################################################################################
################################################################################

#
# noinspection PySimplifyBooleanCheck,PySimplifyBooleanCheck,PySimplifyBooleanCheck,PySimplifyBooleanCheck,PySimplifyBooleanCheck,PySimplifyBooleanCheck,PySimplifyBooleanCheck,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyAttributeOutsideInit,PyUnresolvedReferences,PyUnresolvedReferences,PyUnresolvedReferences,PyUnresolvedReferences
class Plugin(indigo.PluginBase):
####-------------------------------------------------------------------------####
	def __init__(self, pluginId, pluginDisplayName, pluginVersion, pluginPrefs):
		indigo.PluginBase.__init__(self, pluginId, pluginDisplayName, pluginVersion, pluginPrefs)
		self.tagAvailable = deviceTags.setup("shelly", "8E24AA", self)	# Indigo 2026.1 device tags: True if this Indigo has them (tag name, default color, this plugin)

		self.pluginShortName 			= "shellyDirect"

		self.quitNow					= ""
		self.getInstallFolderPath		= indigo.server.getInstallFolderPath()+"/"
		self.indigoPath					= indigo.server.getInstallFolderPath()+"/"
		self.indigoRootPath 			= indigo.server.getInstallFolderPath().split("Indigo")[0]
		self.pathToPlugin 				= self.completePath(os.getcwd())

		major, minor, release 			= indigo.server.version.split(".")
		self.indigoVersion 				= float(major)+float(minor)/10.
		self.indigoRelease 				= release


		self.pluginVersion				= pluginVersion
		self.pluginId					= pluginId
		self.pluginName					= pluginId.split(".")[-1]
		self.myPID						= os.getpid()
		self.pluginState				= "init"

		self.myPID 						= os.getpid()
		self.MACuserName				= pwd.getpwuid(os.getuid())[0]

		self.MAChome					= os.path.expanduser( "~")
		self.userIndigoDir				= self.MAChome + "/indigo/"
		self.indigoPreferencesPluginDir = self.getInstallFolderPath+"Preferences/Plugins/"+self.pluginId+"/"
		self.indigoPluginDirOld			= self.userIndigoDir + self.pluginShortName+"/"
		self.PluginLogFile				= indigo.server.getLogsFolderPath(pluginId=self.pluginId) +"/plugin.log"
		self.showLoginTest 				= pluginPrefs.get('showLoginTest',False)


		formats=	{   logging.THREADDEBUG: "%(asctime)s %(msg)s",
						logging.DEBUG:       "%(asctime)s %(msg)s",
						logging.INFO:        "%(asctime)s %(msg)s",
						logging.WARNING:     "%(asctime)s %(msg)s",
						logging.ERROR:       "%(asctime)s.%(msecs)03d\t%(levelname)-12s\t%(name)s.%(funcName)-25s %(msg)s",
						logging.CRITICAL:    "%(asctime)s.%(msecs)03d\t%(levelname)-12s\t%(name)s.%(funcName)-25s %(msg)s" }

		date_Format = { logging.THREADDEBUG: "%Y-%m-%d %H:%M:%S",
						logging.DEBUG:       "%Y-%m-%d %H:%M:%S",
						logging.INFO:        "%Y-%m-%d %H:%M:%S",
						logging.WARNING:     "%Y-%m-%d %H:%M:%S",
						logging.ERROR:       "%Y-%m-%d %H:%M:%S",
						logging.CRITICAL:    "%Y-%m-%d %H:%M:%S" }
		formatter = LevelFormatter(fmt="%(msg)s", datefmt="%Y-%m-%d %H:%M:%S", level_fmts=formats, level_date=date_Format)

		self.plugin_file_handler.setFormatter(formatter)
		self.indiLOG = logging.getLogger("Plugin")
		self.indiLOG.setLevel(logging.THREADDEBUG)
		self.indiLOG.addFilter(self.dropStopThreadLogs)

		self.indigo_log_handler.setLevel(logging.INFO)
		indigo.server.log("initializing	 ... ")

		indigo.server.log( "path To files:          =================")
		indigo.server.log( "indigo                  {}".format(self.indigoRootPath))
		indigo.server.log( "installFolder           {}".format(self.indigoPath))
		indigo.server.log( "plugin.py               {}".format(self.pathToPlugin))
		indigo.server.log( "Plugin params           {}".format(self.indigoPreferencesPluginDir))

		if self.showLoginTest:
			self.indiLOG.log( 0, "!!!!INFO ONLY!!!!  logger  enabled for   0             !!!!INFO ONLY!!!!")
			self.indiLOG.log( 5, "!!!!INFO ONLY!!!!  logger  enabled for   THREADDEBUG   !!!!INFO ONLY!!!!")
			self.indiLOG.log(10, "!!!!INFO ONLY!!!!  logger  enabled for   DEBUG         !!!!INFO ONLY!!!!")
			self.indiLOG.log(20, "!!!!INFO ONLY!!!!  logger  enabled for   INFO          !!!!INFO ONLY!!!!")
			self.indiLOG.log(30, "!!!!INFO ONLY!!!!  logger  enabled for   WARNING       !!!!INFO ONLY!!!!")
			self.indiLOG.log(40, "!!!!INFO ONLY!!!!  logger  enabled for   ERROR         !!!!INFO ONLY!!!!")
			self.indiLOG.log(50, "!!!!INFO ONLY!!!!  logger  enabled for   CRITICAL      !!!!INFO ONLY!!!!")

		indigo.server.log( "check                   {}  <<<<    for detailed logging".format(self.PluginLogFile))
		indigo.server.log( "Plugin short Name       {}".format(self.pluginShortName))
		indigo.server.log( "my PID                  {}".format(self.myPID))
		indigo.server.log( "set params for indigo V {}".format(self.indigoVersion))

####-------------------------------------------------------------------------####
	def __del__(self):
		indigo.PluginBase.__del__(self)

	###########################		INIT	## START ########################

####-------------------------------------------------------------------------####
	def startup(self):
		try:
			if self.pathToPlugin.find("/"+self.pluginName+".indigoPlugin/")==-1:
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("The pluginname is not correct, please reinstall or rename")
				self.errorLog("It should be   /Libray/....../Plugins/"+self.pluginName+".indigPlugin")
				p=max(0,self.pathToPlugin.find("/Contents/Server"))
				self.errorLog("It is: "+self.pathToPlugin[:p])
				self.errorLog("please check your download folder, delete old *.indigoPlugin files or this will happen again during next update" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("-------  the plugin has stopped, waiting for you to change the name and restart it  ---------------------------" )
				self.errorLog("-------  the plugin has stopped, waiting for you to change the name and restart it  ---------------------------" )
				self.errorLog("-------  the plugin has stopped, waiting for you to change the name and restart it  ---------------------------" )
				self.errorLog("-------  the plugin has stopped, waiting for you to change the name and restart it  ---------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.errorLog("---------------------------------------------------------------------------------------------------------------" )
				self.sleep(100000)
				self.quitNOW="wrong plugin name"
				return

			if not self.checkPluginPath(self.pluginName,  self.pathToPlugin):
				exit()


			self.initFileDir()

			self.writeJson(self.pluginVersion, fName=self.indigoPreferencesPluginDir + "currentVersion")

			self.startTime = time.time()

			self.getDebugLevels()

			self.setVariables()

			self.indiLOG.log(2, " --V {}   initializing  -- ".format(self.pluginVersion))

			self.setupBasicFiles()

			self.startupFIXES()

			self.readConfig()

			self.resetMinMaxSensors(init=True)

			self.setSqlLoggerIgnoreStatesAndVariables()

			self.startHTTPListening()

			self.indiLOG.log(10, "..  startup(self): setting variables, debug ..   finished, doing dev init")

		except Exception as e:
			self.indiLOG.log(50, "--------------------------------------------------------------------------------------------------------------")
			self.indiLOG.log(50, "", exc_info=True)
			self.indiLOG.log(50, "Error in startup of plugin, waiting for 2000 secs then restarting plugin")
			self.indiLOG.log(50, "--------------------------------------------------------------------------------------------------------------")
			self.sleep(2000)
			exit(1)
		return


####-------------------------------------------------------------------------####
	def initFileDir(self):

		try:
			if not os.path.exists(self.indigoPreferencesPluginDir):
				os.mkdir(self.indigoPreferencesPluginDir)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return


	####-------------------------------------------------------------------------####
	def startupFIXES(self): # change old names used
		try:
			return
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return




####-------------------------------------------------------------------------####
	def setupBasicFiles(self):
		try:
			return
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return



####-------------------------------------------------------------------------####
	def getDebugLevels(self):
		try:
			self.debugLevel			= []
			for d in _debugAreas:
				if self.pluginPrefs.get( "debug"+d, False): self.debugLevel.append(d)


		except Exception as e:
			self.indiLOG.log(50, "--------------------------------------------------------------------------------------------------------------")
			self.indiLOG.log(50, "", exc_info=True)
			self.indiLOG.log(50, "Error in startup of plugin, plugin prefs are wrong ")
			self.indiLOG.log(50, "--------------------------------------------------------------------------------------------------------------")
		return




####-------------------------------------------------------------------------####
	def setVariables(self):
		try:
			self.messagesQueue	  			= Queue.Queue()

			self.deviceActionList			= []
			self.repeatConfigPush			= 3*24*60*60
			self.pushRequest 				= -1
			self.queueActive	  			= False
			self.SHELLY						= {}
			self.ignoredChildren		= set() # child device ids switched off in the parent device edit
			self.stateLastWrite			= {} # (devId, state) --> time of last write, see _stateMinWriteSeconds
			self.ENERGYDAY					= {}  # energy today: {devId:{state:{day, today, last}}}
			self.MINMAX						= {}  # sensor statistics: {devId:{state:{day, min, minAt, max, maxAt, integral, seconds, lastValue, lastTime}}}
			self.SUMDEVS					= {}  # sum devices: {sumDevId:{"sources":{slot:(srcDevId, state)}, "values":{slot:value}}}
			self.sumSourceIndex				= {}  # {srcDevId:[sumDevIds]}
			self.subscribedToDevChanges		= False
			self.varExcludeSQLList			= {}
			self.queueList					= []
			self.doNotrestartDev			= ""
			self.executeUpdateStatesDictActive = ""
			self.updateStatesDict			= {}
			self.ipNumberRangeToTest		= []
			self.nextIPSCAN 				= ""
			self.ignoredIPNumbers 			= (self.pluginPrefs.get("ignoredIPNumbers", "")).split(",")
			self.setLogfile(self.pluginPrefs.get("logFileActive2", "standard"))
			self.unfiCurl					= self.pluginPrefs.get( "unfiCurl", "/usr/bin/curl")
			if self.unfiCurl == "curl" or len(self.unfiCurl) < 4:
				self.unfiCurl = "/usr/bin/curl"
				self.pluginPrefs["unfiCurl"] = self.unfiCurl

			self.testHTTPsuccess			= 0
			self.HTTPlisternerTestIP		= "127.0.0.1"
			try:
				xx = (self.pluginPrefs.get("SQLLoggingEnable", "on-on")).split("-")
				self.SQLLoggingEnable ={"devices":xx[0]=="on", "variables":xx[1]=="on"}
			except:
				self.SQLLoggingEnable ={"devices":False, "variables":False}

			try:
				self.tempUnits				= self.pluginPrefs.get("tempUnits", "C")[0]
			except:
				self.tempUnits				= "C"

			try: 	self.tempDigits			 = int(self.pluginPrefs.get("tempDigits", 1))
			except:	self.tempDigits			 = 1

			try: 	self.energyDigits		 = int(self.pluginPrefs.get("energyDigits", 1))
			except:	self.energyDigits		 = 1

			try: 	self.powerDigits		 = int(self.pluginPrefs.get("powerDigits", 1))
			except:	self.powerDigits		 = 1

			self.statsDefault = self.readStatsDefaults(self.pluginPrefs)

			try: 	self.voltageDigits		 = int(self.pluginPrefs.get("voltageDigits", 1))
			except:	self.voltageDigits		 = 1

			try: 	self.currentDigits		 = int(self.currentDigits.get("currentDigits", 1))
			except:	self.currentDigits		 = 1

			self.sensorApiVersion			= self.pluginPrefs.get("sensorApiVersion","1")

			self.portOfIndigoServer			= int(self.pluginPrefs.get("portOfIndigoServer","7980"))
			self.portOfShellyDevices		= int(self.pluginPrefs.get("portOfShellyDevices","80"))

			self.userIDOfShellyDevices		= self.pluginPrefs.get("userIDOfShellyDevices", "")
			self.passwordOfShellyDevices	= self.pluginPrefs.get("passwordOfShellyDevices", "")
			self.IndigoServerIPNumber		= self.pluginPrefs.get("IndigoServerIPNumber", "192.168.1.x")

			self.logStateChanges			= self.pluginPrefs.get("logStateChanges", "no")

			self.gen2SubscribeWs			= self.pluginPrefs.get("gen2SubscribeWs", "on") == "on"
			try:	self.analogChangePercent	= float(self.pluginPrefs.get("analogChangePercent", "3"))
			except:	self.analogChangePercent	= 3.
			try:	self.gen2WsMinUpdateSeconds	= float(self.pluginPrefs.get("gen2WsMinUpdateSeconds", "2"))
			except:	self.gen2WsMinUpdateSeconds	= 2.
			self.wsSrc						= "indigo-shellyDirect-{}".format(os.getpid())
			self.gen2ChildLock				= threading.Lock()
			self.gen2CacheLock				= threading.Lock()
			self.gen2MqttBroker				= self.pluginPrefs.get("gen2MqttBroker", "off") == "on"
			try:	self.gen2MqttPort		= int(self.pluginPrefs.get("gen2MqttPort", "1883"))
			except:	self.gen2MqttPort		= 1883
			self.gen2MqttUser				= self.pluginPrefs.get("gen2MqttUser", "")
			self.gen2MqttPassword			= self.pluginPrefs.get("gen2MqttPassword", "")
			self.autoPushMqttNew			= self.pluginPrefs.get("autoPushMqttNew", "gen2")
			self.mqttBroker					= None
			self.mqttUnknownProbed			= {}	# ip# --> time.time() of last discovery probe for an unknown mqtt client


			self.useCurlOrPymethod				= self.pluginPrefs.get("useCurlOrPymethod", "requests")
			if self.useCurlOrPymethod == "curl" or len(self.useCurlOrPymethod) < 4:
				self.useCurlOrPymethod = "requests"
				self.pluginPrefs["useCurlOrPymethod"] = self.useCurlOrPymethod
			if not self.pluginPrefs.get("switchedToRequests", False):
				# one time on upgrade: requests is the new default, curl installs switch too. picking curl again in config afterwards is kept
				if self.useCurlOrPymethod != "requests":
					self.indiLOG.log(20, "connection method changed from {} to python requests (new default), can be set back in plugin config".format(self.useCurlOrPymethod))
				self.useCurlOrPymethod = "requests"
				self.pluginPrefs["useCurlOrPymethod"]	= "requests"
				self.pluginPrefs["switchedToRequests"]	= True

			self.indigoFolderName		= self.pluginPrefs.get("indigoFolderName", "shelly")
			self.indigoFolderId = indigo.devices.folders.getId(self.indigoFolderName)
			if self.indigoFolderId == 0:
				try:
					ff = indigo.devices.folder.create(self.indigoFolderName)
					self.indigoFolderId = ff.id
				except Exception:
					self.indiLOG.log(40, "", exc_info=True)
					self.indigoFolderId =0


			self.pythonPath					= "/usr/bin/python2.7"
			if os.path.isfile("/Library/Frameworks/Python.framework/Versions/Current/bin/python3"):
				self.pythonPath				= "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"
			elif os.path.isfile("/usr/bin/python2.7"):
				self.pythonPath				= "/usr/bin/python2.7"
			elif os.path.isfile("/usr/bin/python2.6"):
				self.pythonPath				= "/usr/bin/python2.6"

		except Exception as e:
			self.indiLOG.log(50, "--------------------------------------------------------------------------------------------------------------")
			self.indiLOG.log(50, "", exc_info=True)
			self.indiLOG.log(50, "Error in startup of plugin, waiting for 2000 secs then restarting plugin")
			self.indiLOG.log(50, "--------------------------------------------------------------------------------------------------------------")
			self.sleep(2000)
			exit(1)

		self.lastSaveConfig = 0

		return



####-------------------------------------------------------------------------####
	def readConfig(self):  ## only once at startup
		try:
			pass
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return
#

######################################################################################
# 		get config
######################################################################################

	####-------------------------------------------------------------------------####
	def getPrefsConfigUiValues(self):
		(valuesDict, errorsDict) = indigo.PluginBase.getPrefsConfigUiValues(self)
		deviceTags.uiValues(valuesDict)	# Indigo 2026.1 device tags: shows the config section if this Indigo has them
		return (valuesDict, errorsDict)

####-------------------------------------------------------------------------####
	def validatePrefsConfigUi(self, valuesDict):
		statsSqlIgnore.prefsChanged(valuesDict)	# default for the statistics states in the SQL logger changed: all devices
		deviceTags.prefsChanged(valuesDict)	# Indigo 2026.1 device tags: tags on / off or the color changed: all devices of the plugin


		self.debugLevel			= []
		for d in _debugAreas:
			if valuesDict["debug"+d]: self.debugLevel.append(d)

		self.useCurlOrPymethod	= valuesDict["useCurlOrPymethod"]

		self.setLogfile(valuesDict["logFileActive2"])

		self.logStateChanges	= valuesDict["logStateChanges"]

		self.indigoFolderName = valuesDict["indigoFolderName"]
		self.indigoFolderId = indigo.devices.folders.getId(self.indigoFolderName)
		if self.indigoFolderId == 0:
			try:
				ff = indigo.devices.folder.create(self.indigoFolderName)
				self.indigoFolderId = ff.id
			except:
				self.indigoFolderId =0


		changeLogging = False
		try:
			xx = valuesDict["SQLLoggingEnable"].split("-")
			yy = {"devices":xx[0]=="on", "variables":xx[1]=="on"}
			if yy != self.SQLLoggingEnable:
				self.SQLLoggingEnable = yy
				changeLogging = True
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.SQLLoggingEnable = {"devices":True, "variables":True}

		if changeLogging: self.setSqlLoggerIgnoreStatesAndVariables()


		self.tempUnits					= valuesDict["tempUnits"]	# C, F, K
		self.tempDigits					= int(valuesDict["tempDigits"])  # 0/1/2
		self.energyDigits				= int(valuesDict["energyDigits"])  # 0/1/2
		self.powerDigits				= int(valuesDict["powerDigits"])  # 0/1/2
		self.voltageDigits				= int(valuesDict["voltageDigits"])  # 0/1/2
		self.currentDigits				= int(valuesDict["currentDigits"])  # 0/1/2

		newStats = self.readStatsDefaults(valuesDict)
		if newStats != getattr(self, "statsDefault", newStats):
			self.statsDefault = newStats
			for dev in indigo.devices.iter(self.pluginId): # devices set to "default" get / lose their statistics states
				if dev.deviceTypeId != _sumDevType: dev.stateListOrDisplayStateIdChanged()
		self.statsDefault = newStats

		self.IndigoServerIPNumber 		= valuesDict["IndigoServerIPNumber"]
		self.portOfIndigoServer 		= int(valuesDict["portOfIndigoServer"])
		self.userIDOfShellyDevices 		= valuesDict["userIDOfShellyDevices"]
		self.passwordOfShellyDevices 	= valuesDict["passwordOfShellyDevices"]
		self.sensorApiVersion			= valuesDict["sensorApiVersion"]

		self.gen2SubscribeWs			= valuesDict.get("gen2SubscribeWs", "on") == "on"
		try:	self.analogChangePercent	= float(valuesDict.get("analogChangePercent", "3"))
		except:	self.analogChangePercent	= 3.
		try:	self.gen2WsMinUpdateSeconds	= float(valuesDict.get("gen2WsMinUpdateSeconds", "2"))
		except:	self.gen2WsMinUpdateSeconds	= 2.
		if self.gen2SubscribeWs: # (re)start listeners, threads stop by themselves when switched off
			for devId in list(self.SHELLY):
				self.startGen2WsListener(devId)

		oldMqtt = (self.gen2MqttBroker, self.gen2MqttPort, self.gen2MqttUser, self.gen2MqttPassword)
		self.gen2MqttBroker				= valuesDict.get("gen2MqttBroker", "off") == "on"
		try:	self.gen2MqttPort		= int(valuesDict.get("gen2MqttPort", "1883"))
		except:	self.gen2MqttPort		= 1883
		self.gen2MqttUser				= valuesDict.get("gen2MqttUser", "")
		self.gen2MqttPassword			= valuesDict.get("gen2MqttPassword", "")
		self.autoPushMqttNew			= valuesDict.get("autoPushMqttNew", "gen2")
		if oldMqtt != (self.gen2MqttBroker, self.gen2MqttPort, self.gen2MqttUser, self.gen2MqttPassword):
			self.startMqttBroker()

		return True, valuesDict



###-------------------------------------------------------------------------####
###----------menu items            -----------------------------------------####
###-------------------------------------------------------------------------####
	def buttonPrintHelpToLogCALLBACK(self):

		helpText ='  \n'
		helpText +='========== This plugin integrates Shelly wifi devices into Indigo. ======================   \n'
		helpText +='   \n'
		helpText +=' ++ No other software is needed, no special setup on Shellly devices ++   \n'
		helpText +='   \n'
		helpText +='The plugin can read the device status and can send commands to them,  \n'
		helpText +='like relay on/off, light on, red=50% ..   \n'
		helpText +='As soon as the shelly devices are setup (wifi, pi#) the plugin will be able  \n'
		helpText +='to recognize them and add appropriate indigo devices, ready to be used.  \n'
		helpText +='   \n'
		helpText +='== Here the steps for setup  \n'
		helpText +='   \n'
		helpText +='(0)IN THE PLUGIN:  \n'
		helpText +='   Setup indigo config.. set     \n'
		helpText +='    - indigoIP#, port  used on shelly device to send actions to indigo  \n'
		helpText +='    - shelly device userid/passwd if enabled  \n'
		helpText +='    - some other parameter if needed .. use curl or python connect for some older OSX versions use curl  \n'
		helpText +='   \n'
		helpText +='(1) ON THE SHELLY DEVICE  \n'
		helpText +='    Setup shelly device as defned by the shelly manual:  \n'
		helpText +='    Using your phone, connect wifi to shellyxxx AP wifi SSID in phone setup   \n'
		helpText +='    - use browser to connect to 192.168.33.1 (that is a fixed ip#)   \n'
		helpText +='    - setup your home wifi network parameter (SSID, PWD, IP). I prefer using a fixed IP#   \n'
		helpText +='    - Restart.    \n'
		helpText +='   Optional: On regular browser, connect to http://ip# you just set with the phone   \n'
		helpText +='     upgrade device if available, set device parameters as needed, etc  \n'
		helpText +='   \n'
		helpText +='(2) IN THE PLUGIN:  \n'
		helpText +='    To add devices or do a refresh  \n'
		helpText +='    enter IP# / range in menu   \n'
		helpText +='        "Start Shelly device discovery Process for ONE device" or .. "an IP RANGE"  \n'
		helpText +='    It will query the IP# (or range) and check for a propper shelly response    \n'
		helpText +='    When a proper resonse is received, the plugin will add a new Shelly device  \n'
		helpText +='     if does not already exist   \n'
		helpText +='   \n'
		helpText +='(3) OPTIONAL if needed:  \n'
		helpText +='    Edit indigo Shelly device to tune parameters eg:  \n'
		helpText +='    expiration time:  after what time w/o message the device goes to "EXPIRED"  \n'
		helpText +='    polling time: how often should the plugiquerry the device  \n'
		helpText +='    status column: what to show in the status column (only for sensors)  \n'
		helpText +='    set relay and input settings eg default at power on, input button behavior etc  \n'
		helpText +='    IP number: here you can change the IP number of the device  if / when it was changed \n'
		helpText +='   \n'
		helpText +='== How it works:  \n'
		helpText +='   \n'
		helpText +='The plugin is:  \n'
		helpText +='(A) listening to any messages from the devices on a tcp port (set in config, default 7980)  \n'
		helpText +='    the plugin will push action url settings to each shelly device  \n'
		helpText +='    that causes the shelly device to SEND info to the plugin when anything changes  \n'
		helpText +='(B) polling the devices on a regular schedule (1/s .. min., set in dev edit)  \n'
		helpText +='     - http://ip#/settings         gets basic config parameters (dev type, rssi, etc)  \n'
		helpText +='     - http://ip#/status           gets live info eg temp, on/off, RGB, Power ...  \n'
		helpText +='(C) switching shelly devices, on/off set light  using eg:  \n'
		helpText +='     - http://ip#/relay/0?turn=on/off  sets relay 0 on/off  \n'
		helpText +='     - http://ip#/color/0?red=200&green=50&blue=30  sets RGB values  \n'
		helpText +='    etc.  \n'
		helpText +='(D) can set parameters on shelly devices (set in indigo device edit), with:  \n'
		helpText +='     - http://ip#/settings/relay/0?btn_type=toggle     set input button to toggle/momentary/.. \n'
		helpText +='     - http://ip#/settings/light/0?default_state=last  set the power-on state to last/on/off  \n'
		helpText +='     - http://ip#/settings/actions?enabled=true&index=0&name=btn_on_url&urls[]=http://ipofindigo:port/?input=on  to set the action send to indigo \n'
		helpText +='     and many other parameters like night mode ... \n'
		helpText +='(E) Menu option to get and print shelly-EM(3) emeter time series data to logfile  \n'
		helpText +='== REMARKS:   \n'
		helpText +='(A) The plugin will detect IP# changes for relay or temp devices automatically,  \n'
		helpText +='      but not for light bulbs, as they do not send out any updates  \n'
		helpText +='      you can change the IP# of the device in indigo device edit  \n'
		helpText +='(B) You can set a shelly IP# to be ignored, then the plugin will not be updating anything for that device  \n'
		helpText +='(C) There are a few utilities: print device info, push config to the shelly devices, mostly used for debugging  \n'
		helpText +='   \n'
		helpText +='== Currently supported devices:   \n'
		helpText +='  fully tested:   \n'
		helpText +='Shelly-1:                          12V 110-220V one basic relay  \n'
		helpText +='Shelly-1L:                         12V 110-220V one basic relay   w and w/o nutral line \n'
		helpText +='Shelly-1PM:                        12V 110-220Vrelay with internal temp sensor ...  \n'
		helpText +='Shelly-25 2-Relays:                like two Shelly-1PM in one - the plugin creates 2 devices: R1, R2   \n'
		helpText +='                                   the second relay will be added as device: hostName-shellyswitch25-child-1  \n'
		helpText +='          1-ROLLER:                it can also be configured as ONE ROLLER device in device edit  \n'
		helpText +='                                   during discovery it will inherit the current mode (relay/roller)  \n'
		helpText +='                                   but it can also be re-defined to relay-roller-relay in device edit  \n'
		helpText +='Shelly-EM Power 2 Ch. - 1 Relay:   110-220V measures Power, volt, has 1 relay - the plugin creates 3 devices: R + EM1 + EM2   \n'
		helpText +='                                   the EM devices  will be added as device: hostName-shellyem-child-1/2  \n'
		helpText +='Shelly-Duo                         110-220V LED light bulb w color temperature  \n'
		helpText +='Shelly-RGBW Light Bulb:            110-220V LED light bulb with 4 led (RGBW)  \n'
		helpText +='Shelly-RGBW dimmer:                110-220V 4 led dimmer (PWM) for RGBW  \n'
		helpText +='Shelly-Dimmer:                     110-220V dimmer  \n'
		helpText +='Shelly-Temp-Hum:                   battery / usb powered Temp. and Hum. sensor  \n'
		helpText +='Shelly-Flood-Temp:                 Flood alarm and Temperature sensor  \n'
		helpText +='Shelly- ext. oneWire Temp sensor:  External addon for Shelly-1 -1PM for up to 3 oneWire Temp sensors  \n'
		helpText +='                                   the sensors will be added as devices: hostName-ext_temperature-# (1,2,3)  \n'
		helpText +='Shelly- ext. DHT22  sensor:        External addon for Shelly-1 -1PM for 1 DHT22 T&H sensor  \n'
		helpText +='                                   the sensor will be added as devices: hostName-ext_temperature-1 and  hostName-ext_humidity-1  \n'
		helpText +='Shelly Door Window                 Door/window open(when dark or light) / close alarm. Lux and vibration measuremnt  \n'
		helpText +='Shelly Plug                        power outlets w relay and power measurement   \n'
		helpText +='Shelly PlugS                       power outlets w relay and power and energy measurement  \n'
		helpText +='Shelly-Vintage Bulb:               110-220V LED light bulb vintage style  \n'
		helpText +='Shelly-GAS-1:                      Gas sensor, values  "none","medium","high","unknown","test", can set speaker level 1-11,  \n'
		helpText +='                                   start self test, mute, unmute  \n'
		helpText +='i3:                                3 input switches w short, long, double, tripple short/long/long/short push \n'
		helpText +='Button1                            1 input switch/button w rechargeable battery w short, long, double, tripple push  \n'
		helpText +='Shelly-smoke:                      battery,  smoke sensor on/off / temperature sensor   \n'
		helpText +='Shelly-motion:                     shelly motion / light/ vibration/ tamper sensor    \n'
		helpText +='  programmed, but not tested:   \n'
		helpText +='Shelly-EM3 Power 3 Ch. - 1 Relay:  110-220V measures Power, volt, has 1 relay - the plugin creates 4 devices: R + EM1 + EM2 + EM3  \n'
		helpText +='                                   the 3 EM  will be added as device: hostName-sheleeyEM3-child-1/2  \n'
		helpText +='Shelly-PRO4, 4 relay:              220V measures Power, volt, the plugin creates 4 relay devices  \n'
		helpText +='                                   the 2-4 relays will be added as device: hostName-shellypro-child-# (1/2/3)  \n'
		helpText +='Shellytrv:                         thermostat valve for radiators. The hardware only supports C not F  \n'
		helpText +='                                   the plugin can set target temp, position of valve, set boost minutes, enable/select schedules  \n'
		helpText +='                                   setting a valve postion disables target temp   \n'
		helpText +='                                   it is setup as a thermostat w/o cool and fan option  \n'
		helpText +='=========================================================================================   \n'
		helpText +='   \n'
		self.indiLOG.log(20,helpText)



####-------------------------------------------------------------------------####
	def filterEmeterDevices(self, filter="", valuesDict=None, typeId=""):
		xList=[]
		for devId in list(self.SHELLY):
			if devId == 0: continue
			if not self.SHELLY[devId]["deviceEnabled"]: continue
			dev =  indigo.devices[devId]
			if dev.deviceTypeId.find("em-") ==-1: continue

			##self.indiLOG.log(10, "forcing push menu {};  {}".format(devId, self.SHELLY[devId]["ipNumber"]) )
			name= indigo.devices[devId].name
			xList.append([str(devId), name])
		xList.sort(key = lambda x: x[1])
		return xList


####-------------------------------------------------------------------------####
	def filterActiveShellyDevices(self, filter="", valuesDict=None, typeId=""):
		xList=[]
		for devId in list(self.SHELLY):
			if devId != 0:
				if self.SHELLY[devId]["deviceEnabled"]:
					##self.indiLOG.log(10, "forcing push menu {};  {}".format(devId, self.SHELLY[devId]["ipNumber"]) )
					name= indigo.devices[devId].name
					xList.append([str(devId), name])
		xList.sort(key = lambda x: x[1])
		if filter == "": xList.append(["0","all devices"])
		return xList


####-------------------------------------------------------------------------####
	def filterActiveShellyDevicesNotChild(self, filter="", valuesDict=None, typeId="", xx=""):
		xList=[]
		for devId in list(self.SHELLY):
			if devId != 0:
				if not self.SHELLY[devId]["deviceEnabled"]: continue
				if     self.SHELLY[devId]["isChild"]: 		continue
				dev = indigo.devices[devId]
				props = dev.pluginProps
				if  props["isChild"]: continue
				if filter != "" and filter != dev.deviceTypeId: continue
				name= dev.name
				xList.append([str(devId), name])
		xList.sort(key = lambda x: x[1])
		if filter == "": xList.append(["0","all devices"])
		return xList

####-------------------------------------------------------------------------####
	def filterignoredIPNumbers(self, filter="", valuesDict=None, typeId=""):
		xList=[]
		for ipN in self.ignoredIPNumbers:
			if self.isValidIP(ipN):
				xList.append([ipN, ipN])
		xList.append(["0","all ignored IP numbers"])
		return xList

####-------------------------------------------------------------------------####
	def buttonConfirmconfirmpUnIgnoreIPNumberCALLBACK(self, valuesDict, typeId=""):
		ipN = valuesDict.get("ipNumberUnIgnore", "").strip()
		if ipN == "0":
			self.ignoredIPNumbers = []
			self.indiLOG.log(20, "all IP numbers are accepted again")
		elif ipN in self.ignoredIPNumbers:
			self.ignoredIPNumbers.remove(ipN)
			self.indiLOG.log(20, "IP#:{} is accepted again, still ignored:{}".format(ipN, self.ignoredIPNumbers))
		else:
			valuesDict["MSG"] = "select an ignored IP number"
			return valuesDict
		self.pluginPrefs["ignoredIPNumbers"] = (",".join(self.ignoredIPNumbers)).strip(",")
		valuesDict["ipNumberUnIgnore"] = "0"
		valuesDict["MSG"] = "ignored now: {}".format(", ".join(self.ignoredIPNumbers) if self.ignoredIPNumbers != [] else "none")
		return valuesDict

####-------------------------------------------------------------------------####
	def buttonConfirmconfirmpIgnoreIPNumberCALLBACK(self, valuesDict, typeId=""):
		ipN = valuesDict.get("ipNumberIgnore", "").strip()
		if not self.isValidIP(ipN):
			valuesDict["MSG"] = "not a valid IP number: {}".format(ipN)
			return valuesDict
		self.ignoredIPNumbers = [x for x in self.ignoredIPNumbers if x != ""]
		if ipN not in self.ignoredIPNumbers:
			self.ignoredIPNumbers.append(ipN)
			self.indiLOG.log(20, "IP#:{} is ignored now, all ignored:{}".format(ipN, self.ignoredIPNumbers))
			self.pluginPrefs["ignoredIPNumbers"] = (",".join(self.ignoredIPNumbers)).strip(",")
		valuesDict["MSG"] = "ignored now: {}".format(", ".join(self.ignoredIPNumbers))
		return valuesDict


####-------------------------------------------------------------------------####
	def buttonConfirmconfirmIpNumberSetupCALLBACK(self, valuesDict, typeId):
		ip = valuesDict["ipNumber"].strip()
		if self.isValidIP(ip):
			self.ipNumberRangeToTest = [ip, ip]
			self.indiLOG.log(10, "added IP#:{} to shelly discovery process".format(ip) )
			valuesDict["MSG"] = "added IP#:{} to shelly discovery process".format(ip)
		else:
			self.indiLOG.log(10, "bad IP:{} for shelly discovery process".format(ip) )
			valuesDict["MSG"] = "bad IP:{} for shelly discovery process".format(ip)
		return valuesDict




####-------------------------------------------------------------------------####
	def discoveryMenuCALLBACK(self, valuesDict, typeId=""):
		# one menu item for discovery of one ip number (to empty) or a range
		ipFrom = valuesDict.get("ipNumberFrom", "").strip()
		ipTo   = valuesDict.get("ipNumberTo", "").strip()
		if ipTo == "": ipTo = ipFrom
		if not (self.isValidIP(ipFrom) and self.isValidIP(ipTo)):
			valuesDict["MSG"] = "bad IP number: {} - {}".format(ipFrom, ipTo)
			return valuesDict
		if ipFrom.rsplit(".", 1)[0] != ipTo.rsplit(".", 1)[0] or int(ipFrom.rsplit(".", 1)[1]) > int(ipTo.rsplit(".", 1)[1]):
			valuesDict["MSG"] = "range must be in one subnet and from <= to"
			return valuesDict
		self.ipNumberRangeToTest = [ipFrom, ipTo]
		out = ipFrom if ipFrom == ipTo else "{} - {}".format(ipFrom, ipTo)
		self.indiLOG.log(20, "added IP#:{} to shelly discovery process".format(out))
		valuesDict["MSG"] = "discovery started for {}".format(out)
		return valuesDict

####-------------------------------------------------------------------------####
	def buttonConfirmconfirmIpNumberRangeSetupCALLBACK(self, valuesDict, typeId=""):
		ipFrom = valuesDict["ipNumberFrom"].strip()
		ipTo   = valuesDict["ipNumberTo"].strip()
		if self.isValidIP(ipFrom) and self.isValidIP(ipTo):
			self.ipNumberRangeToTest = [ipFrom, ipTo]
			self.indiLOG.log(10, "added IP#s:{} -- {}  to shelly discovery process".format(ipFrom, ipTo) )
		else:
			self.indiLOG.log(10, "bad IP:{} - {} ".format(ipFrom, ipTo) )
		return valuesDict



####-------------------------------------------------------------------------####
	def buttonConfirmconfirmpPuschActionCALLBACK(self, valuesDict, typeId=""):
		devIdSelect = int(valuesDict["devId"])
		valuesDict["MSG"] = "not set: push of config to {}, try cancel first".format(devIdSelect)
		oneOk = False
		for devId in list(self.SHELLY):
			if devId == 0: continue
			if devId == devIdSelect or devIdSelect ==0:
				if self.gen2HasWebhooks(devId): # gen2+: actions = webhooks on the device
					threading.Thread(name=u'self.webhookPush', target=self.gen2PushWebhooksThread, args=(devId,), daemon=True).start()
					valuesDict["MSG"] = "actions push to {} started, see indigo log".format(devId)
					continue
				if self.isGen2(devId): continue
				self.indiLOG.log(20, "forcing push of config to {};  pushIdActive:{}".format(devId, self.SHELLY[devId]["pushIdActive"]) )
				self.indiLOG.log(10, "...last props params send:\n{}".format(json.dumps(self.SHELLY[devId]["lastSuccessfullConfigPush"], sort_keys=True, indent=2)) )
				if self.SHELLY[devId]["pushIdActive"] in ["enabled","waiting", "active"]:
					if devId not in indigo.devices: continue
					#self.indiLOG.log(20, "forcing push of config to {}; test2 passed ".format(devId) )
					try:	dev = indigo.devices[devId]
					except:	continue
					#self.indiLOG.log(20, "forcing push of config to {}; test3 passed ".format(devId) )
					if dev.enabled:
						self.SHELLY[devId]["lastSuccessfullConfigPush"] = {"started":-10,"finished":-10}
						self.SHELLY[devId]["lastRequestedPush"] = time.time()
						self.pushRequest  = time.time()
						self.checkTimeIfPushToDevicesIsRequired = -1
						self.SHELLY[devId]["pushIdActive"] = "new"
						self.indiLOG.log(20, "resetting config push to {}-{}; pushIdActive:{}".format(dev.name, dev.id,  self.SHELLY[devId]["pushIdActive"]) )
						oneOk = True
					else:
						valuesDict["MSG"] = "dev not enabled"
		if oneOk:
			valuesDict["MSG"] = "forcing push of config to {}".format(devId)

		return valuesDict
####-------------------------------------------------------------------------####
	def buttonConfirmconfirmpPuschActionCancelCALLBACK(self, valuesDict, typeId=""):
		devIdSelect = 0
		for devId in list(self.SHELLY):
			if devId == 0: continue
			if devId == devIdSelect or devIdSelect ==0:
				self.SHELLY[devId]["lastSuccessfullConfigPush"] = {"started":time.time(),"finished":time.time()}
				self.SHELLY[devId]["lastRequestedPush"] = 0
				self.SHELLY[devId]["pushIdActive"] = "stop"
				self.pushRequest  = -1
				self.checkTimeIfPushToDevicesIsRequired = time.time() + 1000
				try:	devName = indigo.devices[devId].name
				except:	devName = devId
			self.indiLOG.log(10, "stopping all pushes of config to {}".format(devName) )
		valuesDict["MSG"] = "forcing push of config to all"
		return valuesDict



####-------------------------------------------------------------------------####
	def buttonConfirmconfirmpgetEmeterCvsFileCALLBACK(self, valuesDict, typeId=""):
		devIdSelect = int(valuesDict["devId"])
		if  devIdSelect not in self.SHELLY:
			self.indiLOG.log(10, "bad selection for EM cvs data {}".format(devIdSelect) )
			return valuesDict
		dev = indigo.devices[int(devIdSelect)]
		props = dev.pluginProps
		if not props["isChild"]: return
		page =  "emeter/"+str(int(dev.states["childNo"])-1)+"/em_data.csv"
		self.indiLOG.log(10, "getting EM csv data for {}; with: {}".format(dev.name, page) )
		cvsData = self.getJsonFromDevices(dev.address, page, noJson=True)
		if len(cvsData) > 10:
			valuesDict["MSG"] = "check  ...shellyDirect/plugin.log file "
		else:
			valuesDict["MSG"] = "no data returned"
		self.indiLOG.log(10, "csv data from:{}:\n{}".format(dev.name, cvsData) )
		return valuesDict


####-------------------------------------------------------------------------####
	def buttonConfirmconfirmpRequestStatusCALLBACK(self, valuesDict, typeId=""):
		try:
			devIdSelect = int(valuesDict["devId"])
			for devId in list(self.SHELLY):
				if devId == 0: continue
				if devId == devIdSelect or devIdSelect ==0:
					dev = indigo.devices[devId]
					self.indiLOG.log(10, "sending status request to device:{}".format(dev.name) )
					self.sendStatusRequest(dev)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

		return valuesDict

####-------------------------------------------------------------------------####
	def filterGen2Devices(self, filter="", valuesDict=None, typeId=""):
		xList=[]
		for devId in list(self.SHELLY):
			if devId == 0 or self.SHELLY[devId]["isChild"] or not self.SHELLY[devId]["deviceEnabled"]: continue
			try:	xList.append([str(devId), indigo.devices[devId].name + ("" if self.isGen2(devId) else "  (gen1)")])
			except:	pass
		xList.sort(key = lambda x: x[1])
		xList.append(["-2","all gen2 devices"])
		xList.append(["0","all devices, gen1 + gen2"])
		return xList

####-------------------------------------------------------------------------####
	def buttonGen2PushMqttCALLBACK(self, valuesDict, typeId=""):
		try:
			if self.mqttBroker is None:
				valuesDict["MSG"] = "turn on the MQTT broker in plugin config first"
				return valuesDict
			if not self.isValidIP(self.IndigoServerIPNumber):
				valuesDict["MSG"] = "set the ip number of the indigo server in plugin config first"
				return valuesDict
			devIdSelect = int(valuesDict["devId"])
			nn = 0
			for devId in list(self.SHELLY):
				if devId == 0 or self.SHELLY[devId]["isChild"] or not self.SHELLY[devId]["deviceEnabled"]: continue
				if devIdSelect == -2:
					if not self.isGen2(devId): continue
				elif devId != devIdSelect and devIdSelect != 0: continue
				if self.SHELLY[devId].get("mqttPushActive", False): continue
				self.SHELLY[devId]["mqttPushActive"] = True
				target = self.gen2PushMqttThread if self.isGen2(devId) else self.gen1PushMqttThread
				threading.Thread(name=u'self.pushMqttThread', target=target, args=(devId,), daemon=True).start()
				nn += 1
			valuesDict["MSG"] = "started for {} device(s), see indigo log".format(nn)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return valuesDict

####-------------------------------------------------------------------------####
	def autoPushMqtt(self, devId):
		# new device from discovery: point its MQTT to the plugin broker (gen1: action urls are pushed by the regular config push, MQTT after that)
		try:
			if self.mqttBroker is None or not self.isValidIP(self.IndigoServerIPNumber): return
			if devId not in self.SHELLY or self.SHELLY[devId].get("mqttPushActive", False): return
			gen2 = self.isGen2(devId)
			if self.autoPushMqttNew == "off" or (self.autoPushMqttNew == "gen2" and not gen2): return
			self.SHELLY[devId]["mqttPushActive"] = True
			self.indiLOG.log(20, "new device {}: pushing MQTT settings to device{}".format(indigo.devices[devId].name, "" if gen2 else " in 90 secs, after the action urls"))
			target = self.gen2PushMqttThread if gen2 else self.gen1PushMqttThread
			threading.Thread(name=u'self.pushMqttThread', target=target, args=(devId, 0 if gen2 else 90), daemon=True).start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2PushMqttThread(self, devId, delay=0):
		# point the device mqtt to the plugin broker. sleeping devices (plus h&t) only answer while awake, keep trying for 15 minutes
		try:
			name	= indigo.devices[devId].name
			server	= "{}:{}".format(self.IndigoServerIPNumber, self.gen2MqttPort)
			wanted	= {"enable":True, "server":server, "rpc_ntf":True, "status_ntf":True, "user":self.gen2MqttUser if self.gen2MqttUser != "" else None}
			config	= copy.copy(wanted)
			if self.gen2MqttUser != "": config["pass"] = self.gen2MqttPassword
			setPage	= "rpc/MQTT.SetConfig?config=" + urlQuote(json.dumps(config, separators=(",",":")))
			waitUntil = time.time() + delay
			while time.time() < waitUntil and self.quitNow == "": time.sleep(1)
			waitUntil = time.time() + 15*60
			lastLog	= 0
			while time.time() < waitUntil and devId in self.SHELLY and self.quitNow == "":
				ipNumber = self.SHELLY[devId]["ipNumber"]
				current, retCode = self.execShellySend(ipNumber, "rpc/MQTT.GetConfig", timeoutMax=5)
				if retCode != "0" or not isinstance(current, dict) or "code" in current:
					if time.time() - lastLog > 120:
						self.indiLOG.log(20, "MQTT push {}: device not answering (asleep?), trying for up to 15 minutes, press its button to wake it up".format(name))
						lastLog = time.time()
					time.sleep(5)
					continue
				if all(current.get(key) == wanted[key] for key in wanted):
					self.indiLOG.log(20, "MQTT push {}: already set to server {}, nothing to do".format(name, server))
					return
				ret, retCode = self.execShellySend(ipNumber, setPage, timeoutMax=5)
				if retCode != "0" or not isinstance(ret, dict) or "code" in ret: # rpc errors come back as {"code":-103,"message":..}
					self.indiLOG.log(30, "MQTT push {}: MQTT.SetConfig not accepted, answer:{}".format(name, ret))
					return
				if ret.get("restart_required", False):
					self.execShellySend(ipNumber, "rpc/Shelly.Reboot", timeoutMax=5)
					self.indiLOG.log(20, "MQTT push {}: MQTT set to server {}, device restarts now".format(name, server))
				else:
					self.indiLOG.log(20, "MQTT push {}: MQTT set to server {}".format(name, server))
				return
			self.indiLOG.log(30, "MQTT push {}: not done, device did not answer for 15 minutes".format(name))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		finally:
			try:	self.SHELLY[devId]["mqttPushActive"] = False
			except:	pass
		return

####-------------------------------------------------------------------------####
	def gen1PushMqttThread(self, devId, delay=0):
		# gen1: /settings?mqtt_enable=true&mqtt_server=.. then /reboot. NOTE: gen1 firmware turns the shelly cloud off while MQTT is on
		try:
			name	= indigo.devices[devId].name
			server	= "{}:{}".format(self.IndigoServerIPNumber, self.gen2MqttPort)
			setPage	= "settings?mqtt_enable=true&mqtt_server={}&mqtt_update_period=30".format(urlQuote(server))
			if self.gen2MqttUser != "": setPage += "&mqtt_user={}&mqtt_pass={}".format(urlQuote(self.gen2MqttUser), urlQuote(self.gen2MqttPassword))
			waitUntil = time.time() + delay
			while time.time() < waitUntil and self.quitNow == "": time.sleep(1)
			waitUntil = time.time() + 15*60
			lastLog	= 0
			while time.time() < waitUntil and devId in self.SHELLY and self.quitNow == "":
				ipNumber = self.SHELLY[devId]["ipNumber"]
				current, retCode = self.execShellySend(ipNumber, "settings", timeoutMax=5)
				if retCode != "0" or not isinstance(current, dict) or "mqtt" not in current:
					if time.time() - lastLog > 120:
						self.indiLOG.log(20, "MQTT push {}: device not answering (asleep?), trying for up to 15 minutes, press its button to wake it up".format(name))
						lastLog = time.time()
					time.sleep(5)
					continue
				mqtt = current["mqtt"]
				if mqtt.get("enable", False) and mqtt.get("server", "") == server and (self.gen2MqttUser == "" or mqtt.get("user", "") == self.gen2MqttUser):
					self.indiLOG.log(20, "MQTT push {}: already set to server {}, nothing to do".format(name, server))
					return
				ret, retCode = self.execShellySend(ipNumber, setPage, timeoutMax=5)
				if retCode != "0" or not isinstance(ret, dict) or not ret.get("mqtt", {}).get("enable", False) or ret.get("mqtt", {}).get("server", "") != server:
					self.indiLOG.log(30, "MQTT push {}: settings not accepted, answer:{}".format(name, "{}".format(ret)[:300]))
					return
				self.execShellySend(ipNumber, "reboot", timeoutMax=5)
				self.indiLOG.log(20, "MQTT push {}: MQTT set to server {}, device restarts now. gen1: shelly cloud is off while MQTT is on".format(name, server))
				return
			self.indiLOG.log(30, "MQTT push {}: not done, device did not answer for 15 minutes".format(name))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		finally:
			try:	self.SHELLY[devId]["mqttPushActive"] = False
			except:	pass
		return

####-------------------------------------------------------------------------####
	def childEnableField(self, childType, childNo):
		# device edit of a parent: field childEnable_<child type>_<n>. external sensors are numbered from 0 in the children dict, the others from 1
		return "childEnable_{}_{}".format(childType, int(childNo) + 1 if childType in _externalSensorDevTypes else int(childNo))

####-------------------------------------------------------------------------####
	def childWanted(self, props, childType, childNo):
		# default on. off: the child is not created and ignored if it exists
		try:	return "{}".format(props.get(self.childEnableField(childType, childNo), True)).lower() not in ["false", "0", "no"]
		except Exception:	return True

####-------------------------------------------------------------------------####
	def updateIgnoredChildren(self, parentId, props):
		try:
			children = self.SHELLY[int(parentId)]["children"]
			for childType in children:
				for childNo in children[childType]:
					if self.childWanted(props, childType, childNo):	self.ignoredChildren.discard(children[childType][childNo])
					else:											self.ignoredChildren.add(children[childType][childNo])
		except Exception:
			pass
		return

####-------------------------------------------------------------------------####
	def closedDeviceConfigUi(self, valuesDict, userCancelled, typeId, devId):
		# after the device edit is saved (not in validate: indigo would overwrite the children prop of the parent with the old values)
		try:
			if userCancelled or typeId not in _emptyProps or devId not in self.SHELLY or self.SHELLY[devId].get("isChild", False): return
			if typeId == "shellyevcharger":
				threading.Thread(name=u'self.chargerPushConfig', target=self.chargerPushConfig, args=(devId, dict(valuesDict)), daemon=True).start()
				return
			threading.Thread(name=u'self.createMissingChildren', target=self.createMissingChildren, args=(devId,), daemon=True).start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	####  EV charger settings in device edit: read from the device when the edit opens, only changed values are sent after save (Service.SetConfig id 0)
	def chargerReadConfig(self, devId):
		try:
			if devId not in self.SHELLY: return None
			data, retCode = self.execShellySend(self.SHELLY[devId]["ipNumber"], "rpc/Service.GetConfig?id=0", timeoutMax=3)
			if retCode == "0" and isinstance(data, dict) and "auto_balance" in data: return data
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return None

	def chargerFieldsFromConfig(self, cfg):
		# device config --> device edit field values (all strings / bools)
		ab = cfg.get("auto_balance") or {}
		def txt(x): return "" if x is None else "{}".format(x)
		return {"evc_autoCharge":			bool(cfg.get("auto_charge", False)),
				"evc_insertHandshake":		bool(cfg.get("insert_handshake", False)),
				"evc_chargeLimit":			txt(cfg.get("global_charge_limit") or 0),	# menu, 0 = off (no limit)
				"evc_timeLimit":			txt(cfg.get("global_time_limit") or 0),
				"evc_randomDelay":			bool((cfg.get("randomize_delay") or {}).get("enable", False)),
				"evc_balanceEnable":		bool(ab.get("enable", False)),
				"evc_balanceEmIp":			txt(ab.get("em_ip")),
				"evc_balanceMode":			txt(ab.get("mode", "grid")),
				"evc_balanceMaxCurrent":	txt(ab.get("max_current")),
				"evc_balanceBuffer":		txt(ab.get("current_buffer")),
				"evc_balanceExcludeSelf":	bool(ab.get("exclude_self_current", True)),
				"evc_balancePhase":			txt(ab.get("phase_key")),
				"evc_balanceTimeout":		txt(ab.get("timeout_handle", "keep")),
				"evc_balancePvOverload":	txt(ab.get("pv_overload_handle", "stop"))}

	def chargerConfigToFields(self, values, devId):
		try:
			cfg = self.chargerReadConfig(int(devId)) if "{}".format(devId).isdigit() else None
			if cfg is None:
				values["evc_loaded"] = False
				values["evc_status"] = "charger not reachable: settings are not read and will not be sent"
				return
			values.update(self.chargerFieldsFromConfig(cfg))
			values["evc_loaded"] = True
			values["evc_status"] = "read from the charger at {}".format(datetime.datetime.now().strftime("%H:%M:%S"))
			# list menus need the current device value as option
			for field, known in [("evc_balanceMode", ["grid", "pv"]), ("evc_balanceTimeout", ["keep", "stop"]), ("evc_balancePvOverload", ["stop", "grid"])]:
				if values[field] not in known: self.indiLOG.log(20, "{}: charger setting {} has value >{}<, not in the menu ({})".format(indigo.devices[int(devId)].name, field, values[field], known))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

	def chargerValidate(self, valuesDict, errorDict):
		# numbers or empty (= no limit) ; returns True if ok
		ok = True
		for field, lo, hi, allowEmpty in [("evc_restoreAmps", 6, 32, valuesDict.get("evc_restoreMode", "last") != "fixed"), ("evc_balanceMaxCurrent", 6, 250, False), ("evc_balanceBuffer", 0, 50, False)]:
			value = "{}".format(valuesDict.get(field, "")).strip()
			if value == "" and allowEmpty: continue
			try:
				x = float(value)
				if lo <= x <= hi: continue
			except: pass
			errorDict[field] = "number {}..{}{}".format(lo, hi, " or empty" if allowEmpty else "")
			ok = False
		return ok

	def hhmm(self, text):
		# "7", "7:00", "07:00", "22:30" --> "07:00" ; None if not a 24 hour time
		try:
			parts = "{}".format(text).strip().replace(".", ":").split(":")
			hh = int(parts[0]); mm = int(parts[1]) if len(parts) > 1 and parts[1] != "" else 0
			if len(parts) > 2 or not (0 <= hh <= 23 and 0 <= mm <= 59): return None
			return "{:02d}:{:02d}".format(hh, mm)
		except:	return None

	def chargerWindowPeriodic(self, now):
		# charging time window (device edit or action): at start time send start charging, at stop time stop charging. called once a minute
		try:
			hm = now.strftime("%H:%M")
			weekday = now.weekday() < 5
			for dev in indigo.devices.iter("self.shellyevcharger"):
				if not dev.enabled: continue
				props = dev.pluginProps
				if "{}".format(props.get("evc_windowEnable", False)).lower() != "true": continue
				days = props.get("evc_windowDays", "all")
				if (days == "weekdays" and not weekday) or (days == "weekend" and weekday): continue
				for field, on in [("evc_windowStart", True), ("evc_windowStop", False)]:
					if self.hhmm(props.get(field, "")) != hm: continue
					self.indiLOG.log(20, "{}: charging time window {} {} charging".format(dev.name, hm, "start" if on else "stop"))
					threading.Thread(target=self.gen2ChargerSend, args=(dev, "rpc/Boolean.Set?id=200&value={}".format("true" if on else "false"), dev.id), daemon=True).start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

	def chargerSetWindow(self, dev, values):
		# set the time window in the device props: enable / disable, start / stop hh:mm, days
		enable = "{}".format(values.get("evc_windowEnable", True)).lower() == "true"
		start, stop = self.hhmm(values.get("evc_windowStart", "")), self.hhmm(values.get("evc_windowStop", ""))
		if enable and (start is None or stop is None):
			return "start / stop must be 24 hour times hh:mm, eg 07:00 and 10:00"
		props = dev.pluginProps
		props["evc_windowEnable"] = enable
		if start is not None:	props["evc_windowStart"] = start
		if stop  is not None:	props["evc_windowStop"]  = stop
		if values.get("evc_windowDays", "") in ["all", "weekdays", "weekend"]: props["evc_windowDays"] = values["evc_windowDays"]
		dev.replacePluginPropsOnServer(props)
		msg = "charging window {} {}-{} {}".format("ON" if enable else "OFF", props.get("evc_windowStart", ""), props.get("evc_windowStop", ""), props.get("evc_windowDays", "all"))
		self.indiLOG.log(20, "{}: {}".format(dev.name, msg))
		return msg

	# single setting from action / menu: setting id --> (config path, kind)
	_chargerSettings = {"autoCharge":		(["auto_charge"],						"flag"),
						"chargeLimit":		(["global_charge_limit"],				"numOrNone"),
						"timeLimit":		(["global_time_limit"],					"numOrNone"),
						"randomDelay":		(["randomize_delay", "enable"],			"flag"),
						"balanceEnable":	(["auto_balance", "enable"],			"flag"),
						"balanceMode":		(["auto_balance", "mode"],				"text"),
						"balanceMaxCurrent":(["auto_balance", "max_current"],		"num"),
						"balanceBuffer":	(["auto_balance", "current_buffer"],	"num"),
						"balanceEmIp":		(["auto_balance", "em_ip"],				"text")}

	def chargerSetOne(self, dev, setting, value):
		# returns a message
		try:
			if setting == "currentLimit":
				amps = max(6, min(32, int(float(self.substitute("{}".format(value)).strip()))))
				return "current limit {}A {}".format(amps, "sent" if self.gen2ChargerSend(dev, "rpc/Number.Set?id=200&value={}".format(amps), dev.id) else "NOT accepted")
			if setting in ["start", "stop"]:
				return "{} charging {}".format(setting, "sent" if self.gen2ChargerSend(dev, "rpc/Boolean.Set?id=200&value={}".format("true" if setting == "start" else "false"), dev.id) else "NOT accepted")
			if setting not in self._chargerSettings: return "unknown setting {}".format(setting)
			path, kind = self._chargerSettings[setting]
			value = self.substitute("{}".format(value)).strip()
			if kind == "flag":
				if value.lower() not in ["on", "off", "true", "false", "1", "0", "yes", "no"]: return "value must be on or off"
				x = value.lower() in ["on", "true", "1", "yes"]
			elif kind in ["num", "numOrNone"]:
				if value in ["", "0"] and kind == "numOrNone": x = None # off, no limit
				else:
					try:	x = float(value); x = int(x) if x == int(x) else x
					except:	return "value must be a number{}".format(" or empty (no limit)" if kind == "numOrNone" else "")
			else:
				if value == "": return "value is empty"
				x = value
			config = x
			for key in reversed(path): config = {key:config}
			data, retCode = self.gen2Rpc(self.SHELLY[dev.id]["ipNumber"], "Service.SetConfig", {"id":0, "config":config})
			if retCode != "0" or (isinstance(data, dict) and "code" in data):
				msg = "{} = {} NOT accepted: {}".format(setting, x, data if isinstance(data, dict) else retCode[:50])
				self.indiLOG.log(30, "{}: {}".format(dev.name, msg))
			else:
				msg = "{} = {} sent".format(setting, x)
				self.indiLOG.log(20, "{}: {}".format(dev.name, msg))
			return msg
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return "error, see log"

	def chargerMulti(self, dev, values):
		# several at once ("-" = unchanged): settings in one Service.SetConfig, then max current, start / stop last
		try:
			msgs = []
			def get(field): return "{}".format(values.get(field, "-")).strip()
			config = {}
			if get("m_autoCharge") in ["on", "off"]:	config["auto_charge"] = get("m_autoCharge") == "on"
			if get("m_energy") != "-":					config["global_charge_limit"] = int(get("m_energy")) or None # 0 = off
			if get("m_time") != "-":					config["global_time_limit"]   = int(get("m_time")) or None
			ab = {}
			if get("m_balance") in ["on", "off"]:		ab["enable"] = get("m_balance") == "on"
			if get("m_balanceMode") != "-":				ab["mode"] = get("m_balanceMode")
			if ab != {}: config["auto_balance"] = ab
			if config != {}:
				data, retCode = self.gen2Rpc(self.SHELLY[dev.id]["ipNumber"], "Service.SetConfig", {"id":0, "config":config})
				if retCode != "0" or (isinstance(data, dict) and "code" in data):
					msgs.append("settings {} NOT accepted: {}".format(json.dumps(config), data if isinstance(data, dict) else retCode[:50]))
					self.indiLOG.log(30, "{}: {}".format(dev.name, msgs[-1]))
				else:
					msgs.append("settings {} sent".format(json.dumps(config)))
					self.indiLOG.log(20, "{}: {}".format(dev.name, msgs[-1]))
			if get("m_amps") != "-":					msgs.append(self.chargerSetOne(dev, "currentLimit", get("m_amps")))
			if get("m_start") in ["start", "stop"]:	msgs.append(self.chargerSetOne(dev, get("m_start"), ""))
			return "; ".join(msgs) if msgs != [] else "nothing selected"
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return "error, see log"

	def chargerActionValue(self, values):
		# energy / time limit come from their menus (0 = off), all others from the value text field
		setting = values.get("setting", "")
		if setting == "chargeLimit":	return values.get("valueEnergy", "0")
		if setting == "timeLimit":		return values.get("valueTime", "0")
		return values.get("value", "")

	def chargerCommandsCALLBACKaction(self, action):
		try:
			dev = indigo.devices[action.deviceId]
			if dev.deviceTypeId == "shellyevcharger": self.chargerMulti(dev, action.props)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

	def chargerCommandsCALLBACKmenu(self, valuesDict, typeId=""):
		try:	valuesDict["MSG"] = self.chargerMulti(indigo.devices[int(valuesDict["devId"])], valuesDict)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			valuesDict["MSG"] = "error, select a charger"
		return valuesDict

	def chargerSettingCALLBACKaction(self, action):
		try:
			dev = indigo.devices[action.deviceId]
			if dev.deviceTypeId != "shellyevcharger": return
			if   action.props.get("setting") == "window":	self.chargerSetWindow(dev, action.props)
			elif action.props.get("setting") == "multi":	self.chargerMulti(dev, action.props)
			else:										self.chargerSetOne(dev, action.props.get("setting", ""), self.chargerActionValue(action.props))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

	def chargerSettingCALLBACKmenu(self, valuesDict, typeId=""):
		try:
			dev = indigo.devices[int(valuesDict["devId"])]
			if   valuesDict.get("setting") == "window":	valuesDict["MSG"] = self.chargerSetWindow(dev, valuesDict)
			elif valuesDict.get("setting") == "multi":	valuesDict["MSG"] = self.chargerMulti(dev, valuesDict)
			else:										valuesDict["MSG"] = self.chargerSetOne(dev, valuesDict.get("setting", ""), self.chargerActionValue(valuesDict))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			valuesDict["MSG"] = "error, select a charger"
		return valuesDict

	def chargerPushConfig(self, devId, values):
		try:
			if "{}".format(values.get("evc_loaded", False)).lower() != "true":
				self.indiLOG.log(20, "{}: charger settings were not read when the edit opened, nothing sent".format(indigo.devices[devId].name))
				return
			cfg = self.chargerReadConfig(devId)
			if cfg is None:
				self.indiLOG.log(30, "{}: charger not reachable, settings not sent".format(indigo.devices[devId].name))
				return
			now = self.chargerFieldsFromConfig(cfg)
			def same(field):
				a, b = values.get(field), now[field]
				if isinstance(b, bool): return "{}".format(a).lower() == "{}".format(b).lower()
				try:	return float(a) == float(b)
				except:	return "{}".format(a).strip() == "{}".format(b).strip()
			def num(field):
				value = "{}".format(values.get(field, "")).strip()
				if value == "": return None
				x = float(value)
				return int(x) if x == int(x) else x
			def flag(field): return "{}".format(values.get(field, False)).lower() == "true"
			new = {}
			if not same("evc_autoCharge"):		new["auto_charge"]			= flag("evc_autoCharge")
			if not same("evc_insertHandshake"):	new["insert_handshake"]		= flag("evc_insertHandshake")
			if not same("evc_chargeLimit"):		new["global_charge_limit"]	= num("evc_chargeLimit") or None	# 0 = off
			if not same("evc_timeLimit"):		new["global_time_limit"]	= num("evc_timeLimit") or None
			if not same("evc_randomDelay"):		new["randomize_delay"]		= {"enable":flag("evc_randomDelay")}
			ab = {}
			for field, key, kind in [("evc_balanceEnable", "enable", "flag"), ("evc_balanceEmIp", "em_ip", "text"), ("evc_balanceMode", "mode", "text"), ("evc_balanceMaxCurrent", "max_current", "num"),
									("evc_balanceBuffer", "current_buffer", "num"), ("evc_balanceExcludeSelf", "exclude_self_current", "flag"), ("evc_balancePhase", "phase_key", "text0"),
									("evc_balanceTimeout", "timeout_handle", "text"), ("evc_balancePvOverload", "pv_overload_handle", "text")]:
				if same(field): continue
				if   kind == "flag":	ab[key] = flag(field)
				elif kind == "num":		ab[key] = num(field)
				else:
					value = "{}".format(values.get(field, "")).strip()
					ab[key] = value if value != "" or kind == "text0" else None
			if ab != {}: new["auto_balance"] = ab
			name = indigo.devices[devId].name
			if new == {}:
				if self.decideMyLog("Actions"): self.indiLOG.log(10, "{}: charger settings unchanged, nothing sent".format(name))
				return
			data, retCode = self.gen2Rpc(self.SHELLY[devId]["ipNumber"], "Service.SetConfig", {"id":0, "config":new})
			if retCode != "0" or (isinstance(data, dict) and "code" in data):
				self.indiLOG.log(30, "{}: charger settings {} not accepted, answer:{} {}".format(name, json.dumps(new), retCode[:50], data))
			else:
				self.indiLOG.log(20, "{}: charger settings sent: {}{}".format(name, json.dumps(new), ", charger asks for a restart" if isinstance(data, dict) and data.get("restart_required") else ""))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def createMissingChildren(self, devId):
		# child devices with the option on in the parent device edit that do not exist (deleted) are created. external sensors are created when the device reports them
		try:
			self.sleep(2) # let indigo finish saving the device
			dev = indigo.devices[devId]
			if self.isGen2(devId): # number of children depends on the model
				status, retCode = self.gen2FetchComponents(self.SHELLY[devId]["ipNumber"])
				childList = self.gen2ChildList(dev.deviceTypeId, status if retCode == "0" and isinstance(status, dict) else {})
			else:
				childList = _emptyProps[dev.deviceTypeId]["childTypes_SplitDevices"]
			childList = [childType for childType in childList if childType not in _externalSensorDevTypes]
			if childList == []: return
			with self.gen2ChildLock:
				self.createShellyChildDevice(dev, dev.deviceTypeId, self.SHELLY[devId]["MAC"], self.SHELLY[devId]["ipNumber"], dev.name, childList=childList)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def getChildDevicesPadded(self, children, dev):
		# gen1: devs[n] is channel n. a child that was not created must not shift the following channels: its place is taken by _missingChild
		devs, devNos = self.getChildDevices(children)
		try:
			if devs == []:
				if any(key.find("childEnable_") == 0 and "{}".format(dev.pluginProps[key]).lower() in ["false", "0", "no"] for key in dev.pluginProps): return [_missingChild], []
				return devs, devNos
			if any(childType in _externalSensorDevTypes for childType in children): return devs, devNos
			padded = []
			for childDev, childNo in zip(devs, devNos):
				while len(padded) < int(childNo) - 1: padded.append(_missingChild)
				padded.append(childDev)
			return padded, devNos
		except Exception:
			return devs, devNos

####-------------------------------------------------------------------------####
####  menu: overwrite any state or property of a shellyDirect device (like piBeacon)
####-------------------------------------------------------------------------####
	def filterAllPluginDevices(self, filter="", valuesDict=None, typeId="", targetId=0):
		return [("0", "select device")] + sorted([(str(dev.id), dev.name) for dev in indigo.devices.iter(self.pluginId)], key=lambda x: x[1].lower())

	def overwriteStateList(self, filter="", valuesDict=None, typeId="", targetId=0):
		try:
			dev = indigo.devices[int((valuesDict or {}).get("devId", "0"))]
			return [("0", "select state")] + [(state, state) for state in sorted(dev.states, key=str.lower) if not state.endswith(".ui")]
		except Exception:
			return [("0", "select device first")]

	def overwritePropList(self, filter="", valuesDict=None, typeId="", targetId=0):
		try:
			dev = indigo.devices[int((valuesDict or {}).get("devId", "0"))]
			return [("0", "select property")] + [(prop, prop) for prop in sorted(dev.pluginProps, key=str.lower)]
		except Exception:
			return [("0", "select device first")]

	def overwriteSelectionChanged(self, valuesDict=None, typeId="", devId=0):
		# device or state / property picked: show the current value
		try:
			valuesDict["oldValue"] = ""
			dev = indigo.devices[int(valuesDict.get("devId", "0"))]
			if valuesDict.get("stateName", "0") not in ["", "0"] and valuesDict["stateName"] in dev.states:
				value = dev.states[valuesDict["stateName"]]
				ui = dev.states.get(valuesDict["stateName"] + ".ui", "")
				valuesDict["oldValue"] = "{}{}  ({})".format(value, "  ui: {}".format(ui) if ui not in ["", value] else "", type(value).__name__)
				valuesDict["MSG"] = "enter new value"
			elif valuesDict.get("propertyName", "0") not in ["", "0"] and valuesDict["propertyName"] in dev.pluginProps:
				value = dev.pluginProps[valuesDict["propertyName"]]
				valuesDict["oldValue"] = "{}  ({})".format(value, type(value).__name__)
				valuesDict["MSG"] = "enter new value"
			else:
				valuesDict["MSG"] = "select state" if "stateName" in valuesDict else "select property"
		except Exception:
			valuesDict["MSG"] = "select device"
		return valuesDict

	def overwriteConvert(self, oldValue, newValue):
		# the new value gets the type of the old one
		if isinstance(oldValue, bool):	return newValue.strip().lower() in ["t", "true", "1", "on", "yes"]
		if isinstance(oldValue, int):	return int(float(newValue))
		if isinstance(oldValue, float):	return float(newValue)
		return newValue

	def executeOverwriteState(self, valuesDict=None, typeId="", devId=0):
		try:
			dev = indigo.devices[int(valuesDict.get("devId", "0"))]
			stateName = valuesDict.get("stateName", "0")
			if stateName not in dev.states:
				valuesDict["MSG"] = "select a state first"
				return valuesDict
			oldValue = dev.states[stateName]
			try:	newValue = self.overwriteConvert(oldValue, valuesDict.get("newValue", ""))
			except Exception:
				valuesDict["MSG"] = "ERROR: new value must be a {}".format(type(oldValue).__name__)
				return valuesDict
			newValueUi = valuesDict.get("newValueUi", "").strip()
			if newValueUi != "":	dev.updateStateOnServer(stateName, newValue, uiValue=newValueUi)
			else:					dev.updateStateOnServer(stateName, newValue)
			# statistics (min / max, energy today / week ..) continue from the states: re-read them
			self.MINMAX.pop(dev.id, None)
			self.ENERGYDAY.pop(dev.id, None)
			self.indiLOG.log(20, "overwrite state {}[{}]: old:\"{}\", new:\"{}\"{}".format(dev.name, stateName, oldValue, newValue, ", ui:\"{}\"".format(newValueUi) if newValueUi != "" else ""))
			valuesDict["MSG"] = "state overwritten"
			valuesDict = self.overwriteSelectionChanged(valuesDict)
			valuesDict["MSG"] = "{} = {}  overwritten".format(stateName, newValue)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			valuesDict["MSG"] = "ERROR, see log"
		return valuesDict

	def executeOverwriteProp(self, valuesDict=None, typeId="", devId=0):
		try:
			dev = indigo.devices[int(valuesDict.get("devId", "0"))]
			propertyName = valuesDict.get("propertyName", "0")
			props = dev.pluginProps
			if propertyName not in props:
				valuesDict["MSG"] = "select a property first"
				return valuesDict
			oldValue = props[propertyName]
			try:	newValue = self.overwriteConvert(oldValue, valuesDict.get("newValue", ""))
			except Exception:
				valuesDict["MSG"] = "ERROR: new value must be a {}".format(type(oldValue).__name__)
				return valuesDict
			props[propertyName] = newValue
			dev.replacePluginPropsOnServer(props) # indigo restarts the device, the plugin reads the props again
			self.indiLOG.log(20, "overwrite property {}[{}]: old:\"{}\", new:\"{}\"".format(dev.name, propertyName, oldValue, newValue))
			valuesDict = self.overwriteSelectionChanged(valuesDict)
			valuesDict["MSG"] = "{} = {}  overwritten".format(propertyName, newValue)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			valuesDict["MSG"] = "ERROR, see log"
		return valuesDict

####-------------------------------------------------------------------------####
	def buttonResetEnergyCALLBACK(self, valuesDict, typeId="", devId=0):
		# button in device edit (only visible after the confirm checkbox is ticked): set energy + returned energy counters on the shelly to 0, all channels
		try:
			valuesDict["resetEnergyConfirm"] = False
			dev = indigo.devices[int(devId)]
			parentId = int(dev.pluginProps.get("parentIndigoId", 0) or 0) or dev.id
			threading.Thread(name=u'self.resetEnergy', target=self.resetEnergyThread, args=(parentId,), daemon=True).start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return valuesDict

####-------------------------------------------------------------------------####
	def resetEnergyThread(self, devId):
		try:
			dev		 = indigo.devices[devId]
			ipNumber = self.SHELLY[devId]["ipNumber"]
			failed	 = []
			if self.isGen2(devId):
				status, retCode = self.gen2FetchComponents(ipNumber)
				comps = sorted(comp for comp in status if comp.split(":")[0] in ["emdata", "em1data"]) if retCode == "0" and isinstance(status, dict) else []
				if comps == []:
					self.indiLOG.log(30, "reset energy {}: device not answering or no energy counters found, nothing was reset".format(dev.name))
					return
				for comp in comps:
					ret, retCode = self.gen2Rpc(ipNumber, "EMData.ResetCounters" if comp.split(":")[0] == "emdata" else "EM1Data.ResetCounters", {"id":int(comp.split(":")[1])})
					if retCode != "0" or (isinstance(ret, dict) and "code" in ret): failed.append("{}: {}".format(comp, ret))
				with self.gen2CacheLock: # the old totals must not be written again from the websocket / mqtt cache
					for comp in comps:
						if isinstance(self.SHELLY[devId].get("gen2Cache"), dict): self.SHELLY[devId]["gen2Cache"].pop(comp, None)
			else:
				for channel in range(_gen1EmChannels.get(dev.deviceTypeId, 0)):
					ret, retCode = self.execShellySend(ipNumber, "emeter/{}?reset_totals=1".format(channel))
					if retCode != "0": failed.append("channel {}: {}".format(channel, ret))
			self.energyCounterWasReset(devId)
			if failed == []:	self.indiLOG.log(20, "reset energy {}: energy and returned energy counters are reset on the shelly".format(dev.name))
			else:				self.indiLOG.log(30, "reset energy {}: failed for {}".format(dev.name, failed))
			self.sleep(2)
			self.addToShellyPollerQueue(devId, "status", calledFrom="resetEnergyThread")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def energyCounterWasReset(self, devId):
		# after the reset button: the counters start again from 0. today / week / month .. continue (only increases are added).
		# a reading w the old total that arrives late (message in transit, cached status) must not be counted as new energy: ignored for 60 secs
		try:
			devIds = [devId] + [childId for childType in self.SHELLY[devId].get("children", {}) for childId in self.SHELLY[devId]["children"][childType].values()]
			for dd in devIds:
				for key, stats in self.ENERGYDAY.get(dd, {}).items():
					stats["staleAbove"] = max(stats.get("last", 0.), 1.)
					stats["staleUntil"] = time.time() + 60
					for per in stats.get("at0", {}): stats["at0"][per] -= stats["last"] # switchpoints: - what was used so far, like a counter reset
					stats["at0Changed"] = True
					stats["last"]		= 0.
				try:
					dev = indigo.devices[dd]
					for key in _energyDayStates:
						if key+"Reset" in dev.states: dev.updateStateOnServer(key+"Reset", datetime.datetime.now().strftime(_defaultDateStampFormat))
				except Exception: pass
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def buttonPrintDevPropsStatesCALLBACK(self, valuesDict, typeId="", devId=0):
		# button in device edit: properties + states of this device to the indigo log
		try:
			dev = indigo.devices[int(devId)]
			out = "\n===== device: {}, id:{}, type:{}, address:{}".format(dev.name, dev.id, dev.deviceTypeId, dev.address)
			out += "\n----- properties:"
			props = dev.pluginProps
			for key in sorted(props):
				out += "\n  {:35s}: {!r:30}  {}".format(key, props[key], type(props[key]).__name__)
			out += "\n----- states:"
			for key in sorted(dev.states):
				out += "\n  {:35s}: {!r:30}  {}".format(key, dev.states[key], type(dev.states[key]).__name__)
			self.indiLOG.log(20, out)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return valuesDict

####-------------------------------------------------------------------------####
	def buttonPrintShellyDevInfoCALLBACK(self, valuesDict, typeId=""):

		devIdSelect = int(valuesDict["devId"])
		out = ""
		for devId in list(self.SHELLY):
			if devId == 0: continue
			if devId == devIdSelect or devIdSelect ==0:
				props ={}
				try:
					dev = indigo.devices[devId]
					name = dev.name
					deviceTypeId = dev.deviceTypeId
					props = dev.pluginProps
				except:
					name = "dev does not exist"
					deviceTypeId = "---"
				out += "\n:::::::: dev:{:33s} ID:{:14}  type: {:10s}   ::::::::::\n".format(name, devId, deviceTypeId)
				keys = sorted(self.SHELLY[devId])
				for item in keys:
					out+= "{:33s}:  {}\n".format(item, self.SHELLY[devId][item])
				out += "states --------------------\n"
				dev = indigo.devices[devId]
				indigo.server.log("keys: {}".format(keys))
				keys = sorted(dev.states)
				for item in keys:
					out+= "{:33s}:  {}\n".format(item, dev.states[item])
				keys = sorted(dev.states)
				propList =[]
				out += "props --------------------\n"
				for prop in props:
					for xx in ["SENDTOSHELLYDEVICE-","children", "isParent", "isChild","displaySelect" ]:
						if prop.find(xx) > -1:
							propList.append([prop,props[prop]])
				for item in propList:
					if item[0].find("SENDTOSHELLYDEVICE-") > -1:
							if item[0] not in _settingCmds: continue
							settings = _settingCmds[item[0]][0]+item[1]
							out+= "{:33s}:  {}\n".format("SENDTOSHELLYDEVICE-",settings)
					else:
							out+= "{:33s}:  {}\n".format(item[0],item[1])


				if "action_url" in _emptyProps[dev.deviceTypeId]  and self.sensorApiVersion in _emptyProps[deviceTypeId]["action_url"]:
					for item in _emptyProps[dev.deviceTypeId]["action_url"][self.sensorApiVersion]:
						action = "{}".format(  str((_emptyProps[dev.deviceTypeId]["action_url"][self.sensorApiVersion][item])).replace("': '",":").replace("', '","   ").replace("{","").replace("}","").replace("'","") )
						out += "{:33s}:  {}\n".format(item, action)
		ignoredIPNumbers = self.pluginPrefs.get("ignoredIPNumbers", "")
		if ignoredIPNumbers != "":
			out += "\n---------------------------------------\n"
			out += "{:33s}:  {}\n".format("ignored IP Numbers", ignoredIPNumbers)


		if out !="":
			self.indiLOG.log(10, out )
			indigo.server.log(out)
		return


######################################################################################
	# Indigo Trigger Start/Stop
######################################################################################

####-------------------------------------------------------------------------####
	def triggerStartProcessing(self, trigger):
		self.triggerList.append(trigger.id)

####-------------------------------------------------------------------------####
	def triggerStopProcessing(self, trigger):
		if trigger.id in self.triggerList:
			self.triggerList.remove(trigger.id)

	#def triggerUpdated(self, origDev, newDev):
	#	self.triggerStopProcessing(origDev)
	#	self.triggerStartProcessing(newDev)


######################################################################################
	# Indigo Trigger Firing
######################################################################################

####-------------------------------------------------------------------------####
	def triggerEvent(self, eventId):
		if	time.time() < self.currentlyBooting: # no triggering in the first 100+ secs after boot
			#self.indiLOG.log(10, "triggerEvent: %s suppressed due to reboot" % eventId)
			return
		for trigId in self.triggerList:
			trigger = indigo.triggers[trigId]
			if trigger.pluginTypeId == eventId:
				indigo.trigger.execute(trigger)
		return


######################################################################################
	# dev start / stop / delete / setup
######################################################################################

####-------------------------------------------------------------------------####
	def deviceStartComm(self, dev):
		statsSqlIgnore.applyLater(dev.id)	# statistics states into the SQL logger or not (device edit / plugin config)
		deviceTags.deviceStart(dev)	# Indigo 2026.1 device tags: the tag of this plugin, color from the plugin config
		try:
			if self.decideMyLog("SetupDevices"):
				self.indiLOG.log(10, "deviceStartComm called for {}; dev={}".format(dev.id, dev.name) )

			if False and dev.id == self.doNotrestartDev: return
			if dev.deviceTypeId in _noOnOffDevTypes:
				if "{}".format(dev.pluginProps.get("SupportsOnState", True)).lower() != "false": # existing devices
					props = dev.pluginProps
					props["SupportsOnState"] = False
					dev.replacePluginPropsOnServer(props)
					dev = indigo.devices[dev.id]
				expired = "{}".format(dev.states.get("expired", ""))
				dev.updateStateImageOnServer(indigo.kStateImageSel.EnergyMeterOff if expired.find("-") > -1 and expired.find("no") == -1 else indigo.kStateImageSel.EnergyMeterOn)
			elif dev.deviceTypeId in _onlineOnOffDevTypes and "{}".format(dev.pluginProps.get("SupportsOnState", True)).lower() == "false": # was switched off for a short time
				props = dev.pluginProps
				props["SupportsOnState"] = True
				dev.replacePluginPropsOnServer(props)
				dev = indigo.devices[dev.id]
			dev.stateListOrDisplayStateIdChanged()

			if dev.deviceTypeId == _sumDevType:
				self.startSumDev(dev)
				return

			try: # energy switchpoints (At0) and totals right away, not only when the counter changes next (a phase without load keeps its counter)
				devS = indigo.devices[dev.id]
				chList = []
				self.energyDayStats(devS, chList, force=True)
				if chList != []: self.execUpdateStatesList(devS, chList)
			except Exception:
				self.indiLOG.log(40, "", exc_info=True)

			if "brightness" in dev.states:
				dev.onBrightensToLast = True
				dev.replaceOnServer()
				dev = indigo.devices[dev.id]
			props = dev.pluginProps
			update = False
			if dev.deviceTypeId not in _emptyProps:
				self.indiLOG.log(40, "dev: {}  has wrong deviceTypeId: {}; please delete device and restart plugin".format(dev.name, dev.deviceTypeId))
			else:
				for pp in _emptyProps[dev.deviceTypeId]["props"]:
					if pp not in props:
						props[pp] = copy.copy(_emptyProps[dev.deviceTypeId]["props"][pp])
						update = True
				if update:
					dev.replacePluginPropsOnServer(props)
					dev = indigo.devices[dev.id]

				self.renewShelly(dev)
				if self.decideMyLog("SetupDevices"):
					self.indiLOG.log(10, "deviceStartComm finished for {}; dev={}".format(dev.id, dev.name) )
					self.indiLOG.log(10, "deviceStartComm .... props:{}".format(props) )
					states = "{}".format(dev.states)
					self.indiLOG.log(10, "deviceStartComm  ... states:{}".format(states) )
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "for dev: {}".format(dev.name))
		self.doNotrestartDev = ""
		return


####-------------------------------------------------------------------------####
	def renewShelly(self, dev):
		if dev.deviceTypeId == _sumDevType: return # not a shelly device
		try:

			props = dev.pluginProps
			updateProps = False

			if dev.id not in self.SHELLY:
				self.SHELLY[dev.id] = copy.copy(_emptyShelly)

			for prop in props:
				self.SHELLY[dev.id][prop] = copy.copy(props[prop])

			try:
				children = json.loads(props["children"])
			except:
				props["children"] = "{}"
				children = {}
				updateProps = True

			self.SHELLY[dev.id]["children"] 						= children

			try:	self.SHELLY[dev.id]["parentIndigoId"] 			= int(props["parentIndigoId"])
			except:
					self.SHELLY[dev.id]["parentIndigoId"]			= 0
					props["parentIndigoId"] 						= 0
					updateProps										= True

			try: 	self.SHELLY[dev.id]["expirationSeconds"]		= float(props["expirationSeconds"])
			except:
					self.SHELLY[dev.id]["expirationSeconds"]		= _emptyProps[dev.deviceTypeId]["expirationSeconds"]
					props["expirationSeconds"] 						= _emptyProps[dev.deviceTypeId]["expirationSeconds"]
					updateProps										= True

			try: 	self.SHELLY[dev.id]["pollingFrequency"]			= float(props["pollingFrequency"])
			except:
					self.SHELLY[dev.id]["pollingFrequency"]			= _emptyProps[dev.deviceTypeId]["automaticPollingFrequency"]
					props["automaticPollingFrequency"] 				= _emptyProps[dev.deviceTypeId]["automaticPollingFrequency"]
					updateProps= True

			try: 	self.SHELLY[dev.id]["lastMessageFromDevice"]	= time.mktime(datetime.datetime.strptime( dev.states["lastMessageFromDevice"], _defaultDateStampFormat).timetuple() )
			except: self.SHELLY[dev.id]["lastMessageFromDevice"]	= 0

			try:
				if "started" not in self.SHELLY[dev.id]["lastSuccessfullConfigPush"]:
					self.SHELLY[dev.id]["lastSuccessfullConfigPush"] = {"started":time.time(),"finished":time.time()}
					self.indiLOG.log(20, "setting config push off in renewShelly -1 for devid:{:20}  ".format(dev.id) )
			except Exception:
				self.indiLOG.log(40, "", exc_info=True)
				self.indiLOG.log(20, "resetting config push in renewShelly -2 for devid:{:20}".format(dev.id) )
				self.SHELLY[dev.id]["lastSuccessfullConfigPush"] = {"started":-10,"finished":-10}

			if "lastRequestedPush" not in self.SHELLY[dev.id]:		self.SHELLY[dev.id]["lastRequestedPush"] = 0

			self.SHELLY[dev.id]["devTypeId"] 					 	 = dev.deviceTypeId
			self.SHELLY[dev.id]["deviceEnabled"] 					 = True
			if not props["isChild"]:
				self.SHELLY[dev.id]["queue"] 						 = Queue.Queue()

			if updateProps: 
				dev.replacePluginPropsOnServer(props)		
				dev = indigo.devices[dev.id]

			if not self.SHELLY[dev.id]["isChild"]: self.startShellyDevicePoller("start", shellySelect=dev.id)
			if dev.enabled: self.startGen2WsListener(dev.id)
			# device edit "regular update every": polled at that interval even while websocket / MQTT are connected
			try:	self.SHELLY[dev.id]["regularUpdateSeconds"] = int(dev.pluginProps.get("regularUpdateSeconds", "0"))
			except:	self.SHELLY[dev.id]["regularUpdateSeconds"] = 0
			if dev.enabled and self.gen2HasWebhooks(dev.id): # gen2+ actions (webhooks) on the device, only changed if needed
				threading.Thread(name=u'self.webhookPush', target=self.gen2PushWebhooksThread, args=(dev.id,), daemon=True).start()
			#self.indiLOG.log(10, "shelly at startdev  {} ".format(self.SHELLY))

			if "pushIdActive" not in self.SHELLY[dev.id]:
				if dev.enabled: self.SHELLY[dev.id]["pushIdActive"] = "enabled"
			if not dev.enabled: self.SHELLY[dev.id]["pushIdActive"] = "empty"



			self.updateIgnoredChildren(dev.id, dev.pluginProps)
			if self.pluginState == "init":
				if dev.deviceTypeId == "shellytrv":
					if dev.pluginProps.get("children","{}") == "{}" or not dev.pluginProps.get("isParent",False):
						self.createShellyChildDevice(dev, "shellytrv", dev.states["MAC"], dev.pluginProps["ipNumber"], dev.name)
				if dev.deviceTypeId == "shellyflood": # existing devices: flood = on/off, temperature in a child device
					if "{}".format(dev.pluginProps.get("SupportsSensorValue", True)).lower() != "false":
						props = dev.pluginProps
						props["SupportsSensorValue"] = False
						props["displaySelect"] = "Flood"
						dev.replacePluginPropsOnServer(props)
						dev = indigo.devices[dev.id]
					if dev.pluginProps.get("children","{}") == "{}":
						self.createShellyChildDevice(dev, "shellyflood", dev.states["MAC"], dev.pluginProps["ipNumber"], dev.name)


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)

		return




####-------------------------------------------------------------------------####
	# sum device: adds up power, current, energy states of other (any) indigo devices
####-------------------------------------------------------------------------####
	def sumNumber(self, value):
		# numeric value of a source state, None if not a number
		if isinstance(value, bool): return None
		if isinstance(value, (int, float)): return float(value)
		try:	return float("{}".format(value).strip().split(" ")[0])
		except: return None

####-------------------------------------------------------------------------####
	def filterSumSourceDevices(self, filter="", valuesDict=None, typeId="", targetId=0):
		# all indigo devices that have at least one numeric state, devices with a matching state name first
		# scanning all devices is slow: done once, the 24 device menus of one dialog use the cached scan (30 secs)
		try:
			if time.time() - getattr(self, "sumDevScanTime", 0) > 30:
				scan = []
				for dev in indigo.devices:
					names = ""
					for state, value in dev.states.items():
						if state.endswith(".ui"): continue
						if isinstance(value, bool): continue
						if not isinstance(value, (int, float)) and self.sumNumber(value) is None: continue
						names += state.lower() + " "
					if names != "": scan.append((dev.id, dev.name, names))
				self.sumDevScan = scan
				self.sumDevScanTime = time.time()
			match = _sumCategories.get(filter, {}).get("match", [])
			xList = []
			for devId, name, names in self.sumDevScan:
				if devId == targetId: continue
				hasMatch = any(mm in names for mm in match)
				xList.append([str(devId), ("" if hasMatch else "~ ") + name])
			xList.sort(key=lambda x: x[1].lower())
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			xList = []
		return [["0", "select device"]] + xList

####-------------------------------------------------------------------------####
	def filterSumSourceStates(self, filter="", valuesDict=None, typeId="", targetId=0):
		# numeric states of the device selected in field filter (eg powerDev3)
		xList = []
		try:
			if valuesDict is None: return [["0", "select device first"]]
			srcId = int(valuesDict.get(filter, "0") or 0)
			if srcId <= 0 or srcId not in indigo.devices: return [["0", "select device first"]]
			dev = indigo.devices[srcId]
			for state in sorted(dev.states, key=lambda x: x.lower()):
				if state.endswith(".ui"): continue
				value = dev.states[state]
				if self.sumNumber(value) is None: continue
				xList.append([state, "{} = {}".format(state, value)])
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		if xList == []: return [["0", "no numeric state"]]
		return xList

####-------------------------------------------------------------------------####
	def sumSourceDevCALLBACK(self, valuesDict, typeId="", devId=0):
		# a source device was selected: pick a matching state if the current one does not fit
		try:
			for cat in _sumCategories:
				for slot in range(1, _sumSlots + 1):
					try:	srcId = int(valuesDict.get("{}Dev{}".format(cat, slot), "0") or 0)
					except: srcId = 0
					stateField = "{}State{}".format(cat, slot)
					if srcId <= 0 or srcId not in indigo.devices: continue
					srcDev = indigo.devices[srcId]
					states = srcDev.states
					if valuesDict.get(stateField, "0") in states: continue
					valuesDict[stateField] = "0"
					if srcDev.deviceTypeId == _sumDevType and cat + "Sum" in states:
						# sum of sums: take the sum of the same kind in the unit of that device
						valuesDict[stateField] = cat + "Sum"
						valuesDict["{}Unit{}".format(cat, slot)] = srcDev.pluginProps.get(cat + "SumUnit", _sumCategories[cat]["default"])
						continue
					for state in sorted(states):
						if state.endswith(".ui") or self.sumNumber(states[state]) is None: continue
						if any(mm in state.lower() for mm in _sumCategories[cat]["match"]):
							valuesDict[stateField] = state
							for unit in sorted(_sumCategories[cat]["units"], key=len, reverse=True): # guess unit from state name, eg energy_kWh
								if state.lower().endswith(unit.lower()):
									valuesDict["{}Unit{}".format(cat, slot)] = unit
									break
							break
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return valuesDict

####-------------------------------------------------------------------------####
	def validateSumDev(self, valuesDict, devId):
		errorDict = indigo.Dict()
		try:
			for cat in _sumCategories:
				try:	count = int(valuesDict.get(cat + "Count", "0"))
				except: count = 0
				used = {}
				for slot in range(1, count + 1):
					devField, stateField = "{}Dev{}".format(cat, slot), "{}State{}".format(cat, slot)
					try:	srcId = int(valuesDict.get(devField, "0") or 0)
					except: srcId = 0
					if srcId <= 0:
						continue # empty slot, skipped
					elif srcId == int(devId):
						errorDict[devField] = "can not use itself"
					elif valuesDict.get(stateField, "0") in ["", "0"]:
						errorDict[stateField] = "select a state"
					elif (srcId, valuesDict[stateField]) in used:
						errorDict[devField] = "same device and state as {} {}".format(cat, used[(srcId, valuesDict[stateField])])
					else:
						used[(srcId, valuesDict[stateField])] = slot
				for slot in range(count + 1, _sumSlots + 1): # slots above the count: clear, they are not used
					valuesDict["{}Dev{}".format(cat, slot)]   = ""
					valuesDict["{}State{}".format(cat, slot)] = ""
			if len(errorDict) == 0:
				loop = self.sumLoopCheck(int(devId), valuesDict)
				if loop != "":
					valuesDict["MSG"] = "ERROR: loop " + loop
					errorDict["MSG"] = valuesDict["MSG"]
					return (False, valuesDict, errorDict)
			if len(errorDict) > 0:
				valuesDict["MSG"] = "ERROR: select a state for each source device, each device + state only once"
				errorDict["MSG"] = valuesDict["MSG"]
				return (False, valuesDict, errorDict)
			valuesDict["MSG"] = "OK"
			valuesDict["address"] = ""
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return (True, valuesDict, errorDict)

####-------------------------------------------------------------------------####
	def sumUsedSlots(self, props):
		# {cat:[slot numbers with a source device]} of a sum device, only kinds with at least one source
		used = {}
		for cat in _sumCategories:
			try:	count = int(props.get(cat + "Count", "0"))
			except: count = 0
			for slot in range(1, min(count, _sumSlots) + 1):
				if "{}".format(props.get("{}Dev{}".format(cat, slot), "0")) not in ["", "0"]:
					used.setdefault(cat, []).append(slot)
		return used

####-------------------------------------------------------------------------####
	def sumDeviceStateList(self, dev, stateList):
		# sum device: states only for the kinds (power, current, energy) and slots in use
		have = set(st.get("Key", "") for st in stateList)
		def add(sid, number=True):
			if sid in have: return
			have.add(sid)
			stateList.append(self.getDeviceStateDictForNumberType(sid, sid, sid) if number else self.getDeviceStateDictForStringType(sid, sid, sid))
		for cat, slots in self.sumUsedSlots(dev.pluginProps).items():
			add(cat + "Sum")
			for slot in slots: add("{}{}".format(cat, slot))
			if self.minMaxEnabled(dev, cat):
				for suf in _minMaxSuffixes: add(cat + "Sum" + suf, number=not suf.endswith("At"))
			add("source_" + cat.capitalize(), number=False)
		return stateList

####-------------------------------------------------------------------------####
	def sumSourceIds(self, props):
		# dev ids used as sources in the props of a sum device
		ids = []
		for cat in _sumCategories:
			try:	count = int(props.get(cat + "Count", "0"))
			except: count = 0
			for slot in range(1, count + 1):
				try:	srcId = int(props.get("{}Dev{}".format(cat, slot), "0") or 0)
				except: srcId = 0
				if srcId > 0 and srcId not in ids: ids.append(srcId)
		return ids

####-------------------------------------------------------------------------####
	def sumLoopCheck(self, devId, valuesDict):
		# sum of sums: a sum device must not end up as its own source (A uses B, B uses A); returns the loop as text or ""
		try:
			def name(i):
				try:	return indigo.devices[i].name
				except: return str(i)
			todo = [(srcId, [devId, srcId]) for srcId in self.sumSourceIds(valuesDict)]
			seen = set()
			while todo:
				srcId, path = todo.pop()
				if srcId == devId: return " -> ".join(name(i) for i in path)
				if srcId in seen or srcId not in indigo.devices: continue
				seen.add(srcId)
				srcDev = indigo.devices[srcId]
				if srcDev.deviceTypeId != _sumDevType: continue
				for nextId in self.sumSourceIds(srcDev.pluginProps):
					todo.append((nextId, path + [nextId]))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return ""

####-------------------------------------------------------------------------####
	def startSumDev(self, dev):
		try:
			self.initTypedStates(dev)
			props = dev.pluginProps
			sources = {}
			sumUnit = {}
			for cat in _sumCategories:
				units = _sumCategories[cat]["units"]
				sumUnit[cat] = props.get(cat + "SumUnit", _sumCategories[cat]["default"])
				if sumUnit[cat] not in units: sumUnit[cat] = _sumCategories[cat]["default"]
				try:	count = int(props.get(cat + "Count", "0"))
				except: count = 0
				for slot in range(1, count + 1):
					try:	srcId = int(props.get("{}Dev{}".format(cat, slot), "0") or 0)
					except: srcId = 0
					state = props.get("{}State{}".format(cat, slot), "")
					unit = props.get("{}Unit{}".format(cat, slot), _sumCategories[cat]["default"])
					if unit not in units: unit = _sumCategories[cat]["default"]
					if srcId > 0 and state not in ["", "0"]:
						# factor converts the source value to the unit of the sum
						sources["{}{}".format(cat, slot)] = (srcId, state, unit, units[unit] / units[sumUnit[cat]])
			self.SUMDEVS[dev.id] = {"sources":sources, "sumUnit":sumUnit, "values":{}, "missing":{}, "stats":self.sumStatsRestore(dev, time.time())}
			self.buildSumSourceIndex()
			if sources != {} and not self.subscribedToDevChanges:
				indigo.devices.subscribeToChanges()  # needed to get deviceUpdated for devices of other plugins
				self.subscribedToDevChanges = True
			self.updateSumDev(dev.id)
			self.indiLOG.log(20, "sum device {} started, adding up {} sources".format(dev.name, len(sources)))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def stopSumDev(self, devId):
		try:
			if devId in self.SUMDEVS: del self.SUMDEVS[devId]
			self.buildSumSourceIndex()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def buildSumSourceIndex(self):
		index = {}
		for sumId in self.SUMDEVS:
			for slot, (srcId, state, unit, factor) in self.SUMDEVS[sumId]["sources"].items():
				index.setdefault(srcId, [])
				if sumId not in index[srcId]: index[srcId].append(sumId)
		self.sumSourceIndex = index
		return

####-------------------------------------------------------------------------####
	def sumStatsRestore(self, sumDev, now):
		# after a restart: continue today's min / max / average from the states, if they are from today
		stats = {}
		today = datetime.datetime.fromtimestamp(now).strftime("%Y-%m-%d")
		midnight = time.mktime(datetime.datetime.strptime(today, "%Y-%m-%d").timetuple())
		try:	lastUpdate = time.mktime(datetime.datetime.strptime(sumDev.states["lastSumUpdate"], _defaultDateStampFormat).timetuple())
		except: lastUpdate = 0
		for cat in _sumCategories:
			pre = cat + "SumMin"
			try:
				if "{}".format(sumDev.states[cat + "SumMinTodayAt"])[:10] != today or lastUpdate < midnight: continue
				seconds = max(0., min(now, lastUpdate) - midnight)
				stats[cat] = {"day":today, "min":float(sumDev.states[cat + "SumMinToday"]), "minAt":sumDev.states[cat + "SumMinTodayAt"],
							"max":float(sumDev.states[cat + "SumMaxToday"]), "maxAt":sumDev.states[cat + "SumMaxTodayAt"],
							"integral":float(sumDev.states[cat + "SumAveToday"]) * seconds, "seconds":seconds,
							"lastValue":float(sumDev.states[cat + "Sum"]), "lastTime":now}
			except Exception:
				pass
		return stats

####-------------------------------------------------------------------------####
	def sumStats(self, sumDev, cat, value, now, dec, unit, chList):
		# min, max (w time) and time weighted average of the sum for today; at midnight today --> yesterday
		try:
			if cat + "SumAveToday" not in sumDev.states: return
			allStats = self.SUMDEVS[sumDev.id].setdefault("stats", {})
			nowDT = datetime.datetime.fromtimestamp(now)
			today = nowDT.strftime("%Y-%m-%d")
			nowStr = nowDT.strftime(_defaultDateStampFormat)
			pre = cat + "Sum"
			stats = allStats.get(cat, None)
			if stats is None:
				stats = {"day":today, "min":value, "minAt":nowStr, "max":value, "maxAt":nowStr, "integral":0., "seconds":0., "lastValue":value, "lastTime":now}
				allStats[cat] = stats

			if stats["day"] != today:
				# close the old day at midnight, the last value is valid until then
				midnight = time.mktime(datetime.datetime.strptime(today, "%Y-%m-%d").timetuple())
				dt = max(0., midnight - stats["lastTime"])
				stats["integral"] += stats["lastValue"] * dt
				stats["seconds"]  += dt
				ave = stats["integral"] / stats["seconds"] if stats["seconds"] > 0 else stats["lastValue"]
				chList.append({"key":pre + "MinYesterday",   "value":round(stats["min"], dec), "decimalPlaces":dec, "uiValue":"{:.{}f} {}".format(stats["min"], dec, unit)})
				chList.append({"key":pre + "MinYesterdayAt", "value":stats["minAt"]})
				chList.append({"key":pre + "MaxYesterday",   "value":round(stats["max"], dec), "decimalPlaces":dec, "uiValue":"{:.{}f} {}".format(stats["max"], dec, unit)})
				chList.append({"key":pre + "MaxYesterdayAt", "value":stats["maxAt"]})
				chList.append({"key":pre + "AveYesterday",   "value":round(ave, dec), "decimalPlaces":dec, "uiValue":"{:.{}f} {}".format(ave, dec, unit)})
				midnightStr = today + " 00:00:00"
				stats.update({"day":today, "min":stats["lastValue"], "minAt":midnightStr, "max":stats["lastValue"], "maxAt":midnightStr,
								"integral":0., "seconds":0., "lastTime":midnight})

			dt = max(0., now - stats["lastTime"])
			stats["integral"] += stats["lastValue"] * dt
			stats["seconds"]  += dt
			stats["lastValue"] = value
			stats["lastTime"]  = now
			if value < stats["min"]: stats["min"], stats["minAt"] = value, nowStr
			if value > stats["max"]: stats["max"], stats["maxAt"] = value, nowStr
			ave = stats["integral"] / stats["seconds"] if stats["seconds"] > 0 else value

			for key, val in [("MinToday", stats["min"]), ("MaxToday", stats["max"]), ("AveToday", ave)]:
				val = round(val, dec)
				if sumDev.states[pre + key] != val: chList.append({"key":pre + key, "value":val, "decimalPlaces":dec, "uiValue":"{:.{}f} {}".format(val, dec, unit)})
			for key, val in [("MinTodayAt", stats["minAt"]), ("MaxTodayAt", stats["maxAt"])]:
				if sumDev.states[pre + key] != val: chList.append({"key":pre + key, "value":val})
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def sumDevPeriodic(self):
		# called every minute: a sum device w/o update for 5 minutes rereads all sources and writes its states
		# (midnight roll over, average and lastSumUpdate also when no source changes)
		for sumId in list(self.SUMDEVS):
			if time.time() - self.SUMDEVS[sumId].get("lastUpdate", 0) >= _sumForcedUpdate:
				self.updateSumDev(sumId, force=True)
		return

####-------------------------------------------------------------------------####
	def deviceUpdated(self, origDev, newDev):
		indigo.PluginBase.deviceUpdated(self, origDev, newDev)
		try:
			if newDev.id not in self.sumSourceIndex: return
			for sumId in list(self.sumSourceIndex[newDev.id]):
				self.updateSumDev(sumId, srcDev=newDev)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def updateSumDev(self, sumId, srcDev=None, now=None, force=False):
		# read the source states (all, or only the ones of srcDev), add them up and write the states that changed
		try:
			if now is None: now = time.time()
			if sumId not in self.SUMDEVS or sumId not in indigo.devices: return
			sumData = self.SUMDEVS[sumId]
			sumDev = indigo.devices[sumId]
			changed = False
			for slot, (srcId, state, unit, factor) in sumData["sources"].items():
				if srcDev is not None and srcId != srcDev.id: continue
				raw = None
				if srcDev is not None:
					raw = srcDev.states.get(state, None)
				elif srcId in indigo.devices:
					raw = indigo.devices[srcId].states.get(state, None)
				value = self.sumNumber(raw)
				if value is None:
					if raw != "" and not sumData["missing"].get(slot, False): # "" = no data yet, eg a lower level sum device not started yet
						if srcId not in indigo.devices:
							self.indiLOG.log(30, "sum device {}: source {} dev id:{} does not exist (deleted?), using 0. select the new device in the sum device edit".format(sumDev.name, slot, srcId))
						elif raw is None:
							self.indiLOG.log(30, "sum device {}: source {} dev:{} has no state {}, using 0".format(sumDev.name, slot, indigo.devices[srcId].name, state))
						else:
							self.indiLOG.log(30, "sum device {}: source {} dev:{} state:{} = >{}< is not a number, using 0".format(sumDev.name, slot, indigo.devices[srcId].name, state, raw))
						sumData["missing"][slot] = True
					value = 0.
				else:
					sumData["missing"][slot] = False
					value *= factor
				if sumData["values"].get(slot, None) != value:
					sumData["values"][slot] = value
					changed = True
			if not changed and srcDev is not None: return

			chList = []
			sums = {}
			for cat in _sumCategories:
				unit = sumData["sumUnit"][cat]
				dec = _sumUnitDecimals.get(unit, 3)
				total = 0.
				for slot in range(1, _sumSlots + 1):
					key = "{}{}".format(cat, slot)
					value = round(sumData["values"].get(key, 0.), dec)
					total += value
					if key in sumDev.states and sumDev.states[key] != value:
						chList.append({"key":key, "value":value, "decimalPlaces":dec})
				total = round(total, dec)
				sums[cat] = total
				if cat + "Sum" not in sumDev.states: continue # kind not used, no states
				if sumDev.states[cat + "Sum"] != total:
					chList.append({"key":cat + "Sum", "value":total, "decimalPlaces":dec, "uiValue":"{:.{}f} {}".format(total, dec, unit)})
				if any(slot.startswith(cat) for slot in sumData["sources"]):
					self.sumStats(sumDev, cat, total, now, dec, unit, chList)

			for cat in _sumCategories:
				# source dev ids in slot order, eg source_Power = "1378652208, 51092918"
				key = "source_" + cat.capitalize()
				ids = ", ".join("{}".format(sumData["sources"][cat + str(slot)][0]) for slot in range(1, _sumSlots + 1) if cat + str(slot) in sumData["sources"])
				if key in sumDev.states and sumDev.states[key] != ids: chList.append({"key":key, "value":ids})

			display = sumDev.pluginProps.get("displaySelect", "powerSum")
			cat = display.replace("Sum", "")
			if cat in sums:
				unit = sumData["sumUnit"][cat]
				dec = _sumUnitDecimals.get(unit, 3)
				if sumDev.states.get("sensorValue", None) != sums[cat]:
					chList.append({"key":"sensorValue", "value":sums[cat], "decimalPlaces":dec, "uiValue":"{:.{}f} {}".format(sums[cat], dec, unit)})

			if chList == [] and not force: return
			chList.append({"key":"lastSumUpdate", "value":datetime.datetime.fromtimestamp(now).strftime(_defaultDateStampFormat)})
			sumDev.updateStatesOnServer(chList)
			sumData["lastUpdate"] = now
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def deviceDeleted(self, dev):  ### indigo calls this

		props = dev.pluginProps
		delChild  =[]
		if dev.id in self.SHELLY:
			self.SHELLY[dev.id]["state"] = "stop"
			self.SHELLY[dev.id]["pushIdActive"] = "empty"
			self.sleep(2)
			if 	self.SHELLY[dev.id]["children"] != {}:
				children = self.SHELLY[dev.id]["children"]
				#self.indiLOG.log(10, "devId:{}, children:{}".format(dev.id, children ))
				for devtype in children:
					#self.indiLOG.log(10, "devId:{}, devtype:{}".format(dev.id, devtype ))
					for devNo in children[devtype]:
						#self.indiLOG.log(40, "devId:{}, devNo:{}, devId:{}".format(dev.id, devNo, children[devtype][devNo] ))
						if type(children[devtype][devNo]) == type(1):
							delChild.append(children[devtype][devNo])  # that is the indigo devId of the child

		## this must be a child device, delete children entry at parent
			if  self.SHELLY[dev.id]["isChild"]:
				try:
					if self.SHELLY[dev.id]["parentIndigoId"] in indigo.devices: # if not already gone
						parentDev = indigo.devices[self.SHELLY[dev.id]["parentIndigoId"]]
						parentProps = parentDev.pluginProps
						children = self.SHELLY[parentDev.id]["children"]
						#self.indiLOG.log(10, "devId:{}, children:{}".format(dev.id, children ))
						delDevType =[]
						for devtype in children:
							#self.indiLOG.log(10, "devId:{}, devtype:{}".format(dev.id, devtype ))
							delDevNo =[]
							for devNo in children[devtype]:
								#self.indiLOG.log(40, "devId:{}, devNo:{}, devId:{}".format(dev.id, devNo, children[devtype][devNo] ))
								if children[devtype][devNo] == dev.id: delDevNo.append(devNo)
							#self.indiLOG.log(40, "devId:{}, delDevNo:{}".format(dev.id, delDevNo ))
							for devNo in delDevNo:
								del children[devtype][devNo]
							if children[devtype] =={}: delDevType.append(devtype)
							#self.indiLOG.log(40, "devId:{}, delChild:{}".format(dev.id, delDevType ))
						for devtype in delDevType:
							del children[devtype]

						self.SHELLY[parentDev.id]["children"] = children
						parentProps["children"] = json.dumps(children)
						parentDev.replacePluginPropsOnServer(parentProps)
				except Exception:
					self.indiLOG.log(20, "", exc_info=True)


		try:		del self.SHELLY[dev.id]
		except: 	pass

		for childId in delChild:
			try: 	del self.SHELLY[childId]
			except: pass
			try: 	indigo.device.delete(childId)
			except: pass

		return


####-------------------------------------------------------------------------####
	def deviceStopComm(self, dev):
		try:
			if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "deviceStopComm called for dev={}".format(dev.name) )
		except: pass
		if dev.deviceTypeId == _sumDevType:
			self.stopSumDev(dev.id)
			return
		try:	self.SHELLY[dev.id]["deviceEnabled"] = False
		except: pass
		try:	self.SHELLY[dev.id]["pushIdActive"] = "empty"
		except: pass
		#self.stopShellyDevicePoller( shellySelect=dev.id)


###############################################################################
##############################   DEVICE edit  #################################
####-------------------------------------------------------------------------####
	def getDeviceConfigUiValues(self, pluginProps, typeId="", devId=""):
		try:
			theDictList =  super(Plugin, self).getDeviceConfigUiValues(pluginProps, typeId, devId)
			if typeId == _sumDevType: return theDictList
			if typeId in _resetEnergyDevTypes: theDictList[0]["resetEnergyConfirm"] = False
			if typeId == "shellyevcharger": self.chargerConfigToFields(theDictList[0], devId)
			# daily statistics: old checkbox values (true / false) --> menu default / on / off
			for field in list(theDictList[0].keys()):
				for suffix, typeKey in [("_EnableMinMax", None), ("_EnableToday", "energyToday"), ("_Enable15Min", "energy15")]:
					if not field.endswith(suffix): continue
					value = "{}".format(theDictList[0][field]).lower()
					if value not in ["true", "false"]: continue
					initial = dict(_statsTypes).get(typeKey or field[:-len(suffix)], False)
					theDictList[0][field] = "default" if (value == "true") == initial else ("on" if value == "true" else "off")
			if devId not in self.SHELLY:
				self.indiLOG.log(30, "the shelly device is new, recommended to use menu / scan to create new shelly devices !!")
				theDictList[0]["MSG"] = "use menu/scan to create new shelly devices"
			try: ##Only if it exists already
				if "isParent" in pluginProps and int(devId) in indigo.devices:
					dev = indigo.devices[int(devId)]
					if "sensorNo" in pluginProps and "sensorNo" in dev.states:
							sensorNo = dev.states["sensorNo"]
							try: 	theDictList[0]["sensorNo"] = str(int(sensorNo)-1)
							except: theDictList[0]["sensorNo"] = "0"
				if devId in self.SHELLY:
						theDictList[0]["MAC"] = self.SHELLY[int(devId)]["MAC"]
						theDictList[0]["ipNumber"]  = self.SHELLY[int(devId)]["ipNumber"]


			except Exception:
				self.indiLOG.log(40, "", exc_info=True)
			#self.indiLOG.log(10, "theDictList {}".format(theDictList[0]))
			return theDictList

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "theDictList {}".format(theDictList[0]))
		return theDictList

####-------------------------------------------------------------------------####
	def validateDeviceConfigUi(self, valuesDict, typeId, devId):

		error = ""
		errorDict = indigo.Dict()
		valuesDict["MSG"] = "OK"
		if typeId == _sumDevType: return self.validateSumDev(valuesDict, devId)
		if "regularUpdateSeconds" in valuesDict and "expirationSeconds" in valuesDict: # expiration must be longer than the regular update
			try:
				regular = int(valuesDict["regularUpdateSeconds"])
				if regular > 0 and int(valuesDict["expirationSeconds"]) < 2 * regular:
					valuesDict["expirationSeconds"] = str(next((x for x in [180, 600, 1800, 3600, 50400] if x >= 2 * regular), 50400))
			except: pass
		if typeId == "shellyevcharger":
			if not self.chargerValidate(valuesDict, errorDict): return (False, valuesDict, errorDict)
			for field in ["evc_windowStart", "evc_windowStop"]:
				if self.hhmm(valuesDict.get(field, "")) is None and "{}".format(valuesDict.get("evc_windowEnable", False)).lower() == "true":
					errorDict[field] = "24 hour time hh:mm, eg 07:00 or 22:30"
					return (False, valuesDict, errorDict)
		if typeId == "shellydw" and "displaySelect" in valuesDict: # either open/closed (on/off only) or a number (lux / tilt) as device value
			valuesDict["SupportsSensorValue"] = valuesDict["displaySelect"] != "onOff"
		try:
			dev = indigo.devices[devId]
			props = dev.pluginProps
			devNo = "0"
			newParameters = False
			#self.indiLOG.log(10, "valuesDict {}".format(valuesDict))
			MAC = valuesDict["MAC"]
			ipNumber = valuesDict["ipNumber"]

			if not self.isValidIP(ipNumber):
				valuesDict["MSG"] = "ERROR: bad IP Number"
				errorDict["MSG"] = "bad IP Number"
				return ( False, valuesDict, errorDict )

			if not len(MAC):
				valuesDict["MSG"] = "ERROR: bad MAC Number"
				errorDict["MSG"] = "bad MAC Number"
				return ( False, valuesDict, errorDict )



			if devId not in self.SHELLY:
				for prop in _emptyProps[typeId]["props"]:
					if prop not in valuesDict:
						valuesDict[prop] = _emptyProps[typeId]["props"][prop]
				valuesDict["devNo"] = "0"
				valuesDict["address"] = ipNumber
				self.initShelly(dev, MAC, ipNumber, deviceTypeId=typeId)
				self.deviceActionList.append({"devId":int(devId), "action":"states", "states":{"MAC":MAC,"created":datetime.datetime.now().strftime(_defaultDateStampFormat)} ,"notBefore":time.time() + 1})
				#valuesDict["MSG"] = "ERROR: use menu/scan to create new shelly devices"
				#errorDict["MSG"] = "use menu/scan to create new shelly devices"
				return ( True, valuesDict, errorDict )


			if MAC != self.SHELLY[devId]["MAC"]:
				self.indiLOG.log(20, " replacing mac#:{} with:{}".format(self.SHELLY[devId]["MAC"], MAC))
				dev = indigo.devices[devId]
				dev.updateStateOnServer("MAC",MAC)
				self.SHELLY[devId]["MAC"] = MAC


			if "isParent" in props:
				if valuesDict["ipNumber"] != self.SHELLY[dev.id]["ipNumber"]: self.SHELLY[dev.id]["ipNumber"] = ipNumber
				if dev.address != self.SHELLY[dev.id]["ipNumber"]: valuesDict["address"] = ipNumber


			self.SHELLY[devId]["ipNumber"] = copy.copy(valuesDict["ipNumber"])
			for pp in["pollingFrequency", "expirationSeconds"]:
				try:
					self.SHELLY[devId][pp] = copy.copy(valuesDict[pp])
				except Exception:
					self.indiLOG.log(40, "", exc_info=True)
					self.indiLOG.log(40, "deviceTypeId:  {}, pp::{}::".format(dev.deviceTypeId,pp))
					self.indiLOG.log(40, "replacing w default, valuesDict is: {}".format(valuesDict))
					self.indiLOG.log(40, "_emptyProps: {}".format(_emptyProps[dev.deviceTypeId]))
					self.SHELLY[devId][pp] 	= copy.copy(_emptyProps[dev.deviceTypeId]["props"][pp])
					valuesDict[pp] 			= copy.copy(_emptyProps[dev.deviceTypeId]["props"][pp])

			#check if dev type change for type 25 roller <-> relays
			if dev.deviceTypeId.find("shellyswitch25") == 0 and dev.deviceTypeId.find("child") == -1:
				self.SHELLY[devId]["mode"] 	 = valuesDict["SENDTOSHELLYDEVICE-mode"]
				valuesDict["mode"]			 = valuesDict["SENDTOSHELLYDEVICE-mode"]
				if   dev.deviceTypeId == "shellyswitch25" and 		 valuesDict["SENDTOSHELLYDEVICE-mode"] == "roller":
					newParameters			= True
					valuesDict["isRelay"]	= False
					valuesDict["isParent"]	= False
					self.indiLOG.log(20, "{} changing devtype to roller".format(dev.name))
					devs, devNos = self.getChildDevices(self.SHELLY[devId]["children"])
					for dd in devs:
						try: indigo.devices.delete(dd.id)
						except:pass
					self.SHELLY[devId]["children"] = {}
					self.SHELLY[devId]["isParent"] = False
					self.deviceActionList.append({"devId":dev.id,"action":"changeDeviceTypeId","value":"shellyswitch25-roller"})
					return ( True, valuesDict )

				elif dev.deviceTypeId == "shellyswitch25-roller" and valuesDict["SENDTOSHELLYDEVICE-mode"] == "relay":
					newParameters			= True
					valuesDict["isParent"]	= True
					valuesDict["isRelay"]	= True
					self.indiLOG.log(20, "{} changing devtype to 2 relays".format(dev.name))
					self.deviceActionList.append({"devId":dev.id,"action":"changeDeviceTypeId","value":"shellyswitch25"})
					return ( True, valuesDict )

			if "isRGBWDevice" in valuesDict and valuesDict["isRGBWDevice"] and "rgbSetup" in valuesDict:
				if valuesDict["rgbSetup"] == "RGBW":
					valuesDict["SupportsColor"] = True
					valuesDict["SupportsRGB"] 	= True
					valuesDict["SupportsWhite"] = True
					valuesDict["SupportsRGBandWhiteSimultaneously"] = True
					valuesDict["SupportsWhiteTemperature"] = False

				elif valuesDict["rgbSetup"] == "RGB":
					valuesDict["SupportsColor"] = True
					valuesDict["SupportsRGB"] 	= True
					valuesDict["SupportsWhite"] = False
					valuesDict["SupportsRGBandWhiteSimultaneously"] = False
					valuesDict["SupportsWhiteTemperature"] = False

				elif valuesDict["rgbSetup"] == "WT":
					valuesDict["SupportsColor"] = True
					valuesDict["SupportsRGB"] 	= False
					valuesDict["SupportsWhite"] = True
					valuesDict["SupportsRGBandWhiteSimultaneously"] = False
					valuesDict["SupportsWhiteTemperature"] = True
				self.addToStatesUpdateDict(dev.id,"rgbwSetup", valuesDict["rgbSetup"])

			if props["isParent"]:
				valuesDict["address"] = copy.copy(valuesDict["ipNumber"])
				children = self.SHELLY[devId]["children"]
				if children != {}:
					childDevs, devNos = self.getChildDevices(children)
					for childDev in childDevs:
						childProps = childDev.pluginProps
						for pp in["ipNumber"]:
							childProps[pp] = copy.copy(valuesDict[pp])
							self.SHELLY[childDev.id][pp] = copy.copy(valuesDict[pp])
						for pp in[ "pollingFrequency", "expirationSeconds"]:
							childProps[pp] = float(copy.copy(valuesDict[pp]))
							self.SHELLY[childDev.id][pp] = copy.copy(valuesDict[pp])
						childProps["address"] = copy.copy(valuesDict["ipNumber"])
						childDev.replacePluginPropsOnServer(childProps)

			if not props["isChild"]:
				for pp in valuesDict:
					if pp.find("SENDTOSHELLYDEVICE-") ==-1: continue
					if "devNo" not in props: props["devNo"] = "0"
					test = copy.copy(valuesDict[pp].replace("/0?","/"+props["devNo"]+"?") )
					if pp not in props or test != props[pp]: newParameters = True
					valuesDict[pp] = copy.copy(test)
					self.SHELLY[devId][pp] = copy.copy(valuesDict[pp])

			#copy changes from child to parent props button settings, as only the parent will push
			if props["isChild"]:
				int(props["parentIndigoId"])
				parentDev = indigo.devices[int(props["parentIndigoId"])]
				parentProps = parentDev.pluginProps
				for pp in valuesDict:
					if pp.find("SENDTOSHELLYDEVICE-") ==-1: continue
					test = copy.copy(valuesDict[pp].replace("/0?","/"+props["devNo"]+"?"))
					if pp not in parentProps or test != parentProps[pp]: newParameters = True
					parentProps[pp] = copy.copy(test)
					self.SHELLY[devId][pp] = copy.copy(valuesDict[pp])
				if newParameters:
					parentDev.replacePluginPropsOnServer(parentProps)
					self.indiLOG.log(20, "resetting config pushstart in validate dev to: {}".format(dev.name))
					self.SHELLY[parentDev.id]["lastSuccessfullConfigPush"] = {"started":-10,"finished":-10}
					self.SHELLY[devId]["lastRequestedPush"] = time.time()


			if newParameters:
				self.indiLOG.log(20, "resetting config pushstart in validate dev to: {}".format(dev.name))
				self.SHELLY[devId]["lastSuccessfullConfigPush"] = {"started":-10,"finished":-10}
				self.pushRequest = time.time()

			self.updateIgnoredChildren(devId, valuesDict) # child devices on / off from the parent device edit

		except Exception as e:
			self.indiLOG.log(40, "", exc_info=True)
			errorDict["MSG"] = "{}".format(e)
			valuesDict["MSG"] =  "{}".format(e)
			return ( False, valuesDict, errorDict )

		return ( True, valuesDict )

###############################################################################
##############################   DEVICE edit end  ############################


####-------------------------------------------------------------------------####
	###########################	   MAIN LOOP  ############################
####-------------------------------------------------------------------------####
	def initConcurrentThread(self):



		now = datetime.datetime.now()
		self.quitNow		  = ""

		self.startTime		  = time.time()


		for ii in range(2):
			if self.pluginPrefs.get("IndigoServerIPNumber","") != "": break
			self.sleep(10)

		self.lastMinuteChecked	= -1
		self.lasthourChecked 	= now.hour
		self.lastDayChecked		= -1
		self.lastSecChecked		= 0
		self.countLoop			= 0
		self.currentVersion		= 7.0
		self.checkTimeIfPushToDevicesIsRequired = time.time() + 200

		if self.currentVersion != self.pluginVersion:
			# will put future updates here
			pass

		self.lastUpdateSend = time.time()
		self.pluginState	= "run"

		self.initShelly(0,  "0", "0")


		self.indiLOG.log(10, "..  setting up internal dev tables")
		for dev in indigo.devices.iter(self.pluginId):
			self.renewShelly(dev)
			if not dev.enabled:
				if dev.id in self.SHELLY: self.SHELLY[dev.id]["deviceEnabled"] = False

		self.startMqttBroker()

		return






####-----------------   main loop          ---------
	def runConcurrentThread(self):

		self.dorunConcurrentThread()
		self.sleep(2)
		if self.quitNow !="":
			indigo.server.log("runConcurrentThread stopping plugin due to:  ::::: " + self.quitNow + " :::::")
			serverPlugin = indigo.server.getPlugin(self.pluginId)
			serverPlugin.restart(waitUntilDone=False)

		subprocess.call("/bin/kill -9 {}".format(self.myPID), shell=True )

		return



####-----------------   main loop          ---------
	def dorunConcurrentThread(self):

		self.initConcurrentThread()

		self.testHTTPlistener()

		if self.logFileActive !="standard":
			indigo.server.log("..  initialized")
			self.indiLOG.log(10, "..  initialized, starting loop" )
		else:
			indigo.server.log("..  initialized, starting loop ")


		########   ------- here the loop starts	   --------------
		try:
			while self.quitNow == "":
				self.countLoop += 1
				self.sleep(3)

				if self.countLoop > 2:
					anyChange = self.periodCheck()

		except self.StopThread:
			indigo.server.log("stop requested from indigo ")
		self.stopShellyDevicePoller()
		self.stopMqttBroker()

		if self.quitNow != "": indigo.server.log( "quitNow: {} --- you might see an indigo error message, can be ignored ".format(self.quitNow))
		else: indigo.server.log("quitNow:  empty")

		self.pluginState = "stop"


		return

####-------------------------------------------------------------------------####
#  periods checks every x secs / hour / day
####-------------------------------------------------------------------------####
	def periodCheck(self):
		anyChange= False
		try:
			now = datetime.datetime.now()
			self.checkForNewScanRequest()
			self.checkForDeviceAction()

			if self.pushRequest >0 and time.time() - self.pushRequest > 0:
				self.checkIfPushToDevicesIsRequired(now, pushNow=True)

			if self.lastMinuteChecked == now.minute: return
			self.lastMinuteChecked = now.minute

			self.checkForExpiredDevices(now)

			self.sumDevPeriodic()

			self.energyIntervalPeriodic()

			self.chargerWindowPeriodic(now)

			self.checkIfHTTPListernProcessRunsOk()

			if self.lasthourChecked == now.hour: return
			self.lasthourChecked = now.hour
			self.checkIfPushToDevicesIsRequired(now)

			self.testHTTPlistener()

			self.resetMinMaxSensors()



		except Exception:
			self.indiLOG.log(40, "", exc_info=True)

		return anyChange


###-------------------------------------------------------------------------####
	def dropStopThreadLogs(self, record):
		# at reload / stop indigo ends the threads w StopThread from self.sleep(). the "except Exception:" blocks catch it
		# and would log it as an error with traceback, but that is the normal way to stop, nothing to report
		try:
			if record.exc_info and record.exc_info[0] is not None and issubclass(record.exc_info[0], self.StopThread): return False
		except Exception:
			pass
		return True

###-------------------------------------------------------------------------####
	def checkForDeviceAction(self):
		try:
			if self.deviceActionList == []: 
				self.sleep(0.1) # wait for any late updates
				if self.deviceActionList == []:  return 
			copydeviceActionList = copy.copy(self.deviceActionList)
			delAction =[]
			ii = 0
			for action in copydeviceActionList:
				if "devId" in action:
					dev = indigo.devices[action["devId"]]
					if action["action"] == "changeDeviceTypeId":
						dev = indigo.device.changeDeviceTypeId(dev, action["value"])

						if action["value"] == "shellyswitch25":
							#recreate child device if not present
							props = dev.pluginProps
							props["isParent"] = True
							dev.replacePluginPropsOnServer(props)
							dev = indigo.devices[dev.id]
							if len(self.SHELLY[dev.id]["children"]) == 0:
								self.createShellyChildDevice( dev, "shellyswitch25", self.SHELLY[dev.id]["MAC"], self.SHELLY[dev.id]["ipNumber"], dev.name)
							dev.description ="Host of ..."
							dev.replaceOnServer()

						elif action["value"] == "shellyswitch25-roller":
							dev.description = "On=close=100%"
							dev.replaceOnServer()
							children = self.SHELLY[dev.id]["children"]
							devs, devNos = self.getChildDevices(children)
							for dd in devs:
								indigo.device.delete(dd.id)
								del self.SHELLY[dd.id]
							dev = indigo.devices[dev.id]
							props = dev.pluginProps
							self.SHELLY[dev.id]["children"] = {}
							self.SHELLY[dev.id]["isParent"] = False
							props["children"] = {}
							props["isParent"] = False
							dev.replacePluginPropsOnServer(props)
						self.indiLOG.log(20, "{} changed devtype to {}, need to edit device again and save".format(dev.name, action["value"]))
						delAction.insert(0,ii)

					if action["action"] == "checkStatus" and time.time() - action["notBefore"] < 0:
						self.addToShellyPollerQueue( action["devId"], "status", now=True, calledFrom="checkForDeviceAction")
						self.indiLOG.log(10, "{} checking status after action".format(dev.name))
						delAction.insert(0,ii)

					if action["action"] == "states" and time.time() - action["notBefore"] < 0:
						for state in action["states"]:
							dev.updateStateOnServer(state, action["states"][state])
						self.indiLOG.log(10, "{} adding missing states ".format(dev.name))
						delAction.insert(0,ii)
				ii += 1

			#remove action from the end
			for jj in range(len(delAction)):
				del self.deviceActionList[delAction[jj]]

			return
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.deviceActionList = []
		return

###-------------------------------------------------------------------------####
	def checkIfHTTPListernProcessRunsOk(self):
		try:
			if self.testHTTPsuccess != 0:
				if time.time() - self.testHTTPsuccess  > 100:
					self.indiLOG.log(40, "HTTPlisten test failed not working, please restart plugin")
				else:
					self.indiLOG.log(10, "HTTPlisten test sucessfull")
				self.testHTTPsuccess = 0
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

###-------------------------------------------------------------------------####
	def checkIfPushToDevicesIsRequired(self, now, pushNow=False):
		try:
			#self.indiLOG.log(10, "checkIfPushToDevicesIsRequired dt min {}, push {}".format(time.time() - self.checkTimeIfPushToDevicesIsRequired, pushNow))
			if time.time() - self.checkTimeIfPushToDevicesIsRequired < 0 :
				return
			if time.time() - self.checkTimeIfPushToDevicesIsRequired < 24*60*60 and not pushNow:
				return
			self.checkTimeIfPushToDevicesIsRequired  = time.time() + 30
			if now.hour != 1 and not pushNow: return
			for devId in list(self.SHELLY):
				if devId == 0: continue
				if self.SHELLY[devId]["isChild"]: continue


				try: # just in case not properly defined
					self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"]
				except:
					self.SHELLY[devId]["lastSuccessfullConfigPush"] = {"started":-10,"finished":-10}
					self.indiLOG.log(20, "resetting config push in checkIfPushToDevicesIsRequired for devid:{:20}".format(devId) )

				if self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] < 0 or (pushNow and time.time() - self.SHELLY[devId]["lastRequestedPush"] < 10 ):
					if self.SHELLY[devId]["pushIdActive"] in ["enabled","waiting","new"]:
						self.indiLOG.log(10, "checkIfPushToDevicesIsRequired: {}; pushIdActive={}, pushRequest:{}".format(devId, self.SHELLY[devId]["pushIdActive"], self.fromTimeToDate(self.pushRequest)))
						self.addToPushConfigToShellyDeviceQueue(devId)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

###-------------------------------------------------------------------------####
	def checkForExpiredDevices(self, now):
		try:
			delShelly =[]
			for devId in list(self.SHELLY):
				if devId >0:
					try: dev = indigo.devices[devId]
					except:
						delShelly.append(devId)
						continue
					if "expired" not in dev.states: continue
					if devId in self.ignoredChildren: continue
					if time.time() - self.startTime > 300: # no expiration in first 5 minutes after start, give it time to receive messages
						props = dev.pluginProps
						if time.time() - self.SHELLY[devId]["lastMessageFromDevice"] > float(self.SHELLY[devId]["expirationSeconds"]):
							try:
								if dev.states["expired"].find("no") == 0 or len(dev.states["expired"]) < 10: # either "no ...  datestring" or  (empty or junk, must have datestring if not simply "no" )
									if type(self.SHELLY[devId]["lastMessageFromDevice"]) == type("") or type(self.SHELLY[devId]["expirationSeconds"]) == type(""): 
										self.indiLOG.log(20,f"device not properly defined: devId {devId}/{dev.name} info:{self.SHELLY[devId]}")
										continue

									self.indiLOG.log(10, "setting dev:{} to expired; minutes since last contact:{:.0f};  expiration Setting:{:.0f}[Min]".format(dev.name, (time.time() - self.SHELLY[devId]["lastMessageFromDevice"])/60, self.SHELLY[devId]["expirationSeconds"]/60))
									if dev.deviceTypeId in _onlineOnOffDevTypes and "onOffState" in dev.states:
										dev.updateStateOnServer("onOffState", False)
										dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOff)
									else:
										dev.updateStateImageOnServer(indigo.kStateImageSel.EnergyMeterOff if dev.deviceTypeId in _noOnOffDevTypes else indigo.kStateImageSel.SensorOff)
									dev.updateStateOnServer("expired", now.strftime(_defaultDateStampFormat))
							except Exception:
								self.indiLOG.log(40, "", exc_info=True)
								self.indiLOG.log(20,f"devId {devId} dev info:{ self.SHELLY[devId]}")
								continue

					self.SHELLY[devId]["deviceEnabled"]  = dev.enabled

			for devId in delShelly:
				self.indiLOG.log(10, "deleting {} {}".format(devId, self.SHELLY[devId]))
				del self.SHELLY[devId]
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return


####-------------------------------------------------------------------------####
	def checkForNewScanRequest(self):
		try:
			if self.ipNumberRangeToTest == []: return

			rangestart = int(self.ipNumberRangeToTest[0].split(".")[3])
			rangeEnd   = int(self.ipNumberRangeToTest[1].split(".")[3]) + 1
			ip0        = self.ipNumberRangeToTest[1].split(".")
			ip0        = ip0[0]+"."+ip0[1]+"."+ip0[2]+"."
			self.ipNumberRangeToTest = []
			for ipx in range(rangestart, rangeEnd):
				self.nextIPSCAN = ip0 + str(ipx)
				for devId in list(self.SHELLY):
					if devId == 0: continue
					if self.nextIPSCAN == self.SHELLY[devId]["ipNumber"]:
						self.indiLOG.log(10, "SHELLY discovery: skipping ip# {}, alread exists".format(self.nextIPSCAN))
						self.nextIPSCAN = ""
						break
				if self.nextIPSCAN == "": continue
				self.indiLOG.log(10, "SHELLY discovery: probing  ip# {}, for 20 secs".format(self.nextIPSCAN))
				self.SHELLY[0]["ipNumber"] = self.nextIPSCAN
				self.addToShellyPollerQueue(0, "settings", calledFrom="checkForNewScanRequest")
				for ii in range (20):
					time.sleep(1)
					if self.nextIPSCAN == "": break
			self.indiLOG.log(10, "SHELLY discovery: finished")

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def testHTTPlistener(self):
		try:
			self.SHELLY[0]["ipNumber"] = self.HTTPlisternerTestIP
			self.testHTTPsuccess = time.time()
			if self.decideMyLog("HTTPlistener"): self.indiLOG.log(10, "..  starting http listener TEST @:http://{}:{}/test".format(self.HTTPlisternerTestIP, self.portOfIndigoServer) )
			self.getJsonFromDevices( self.HTTPlisternerTestIP, "test", jsonAction="", port = str(self.portOfIndigoServer), testHTTP=True)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return


####-------------------------------------------------------------------------####
	def performActionList(self):
		return


####-------------------------------------------------------------------------####
	def checkDay(self,now):
		return


####-------------------------------------------------------------------------####
# receiving data in queue add to list to work on
####-------------------------------------------------------------------------####
	def addtoAnalyzePollerQueue(self, data):
		try:
			self.messagesQueue.put(data)
			if not self.queueActive:
				self.workOnQueue()

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data:{}".format(data))
		return


####-------------------------------------------------------------------------####
	def workOnQueue(self):
		try:
			self.queueActive  = True
			while not self.messagesQueue.empty():
				items = self.messagesQueue.get()
				#if self.decideMyLog("Polling"): self.indiLOG.log(10, "workOnQueue  items:{}".format(items))
				for ii in range(40):
					if self.queueList == "update" : break
					if self.queueList == ""		  : break
					if ii > 0:	pass
					time.sleep(0.05)
				self.execUpdate(items)
				self.queueList = "update"
			self.messagesQueue.task_done()
			self.queueActive  = False
			self.queueList = ""
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return




####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####
# this where we get incoming message:
#  first check if the device alread exists (shellyIndigoDevNumber exists& IP# is known)   or if it is an action ()
# if dev does not exist, try to create
# then fill indigo dev states
####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####

	def execUpdate(self, items):
		try:
			if self.decideMyLog("Polling"): self.indiLOG.log(10, "queue received: items:{}".format(items) )

			if "shellyIndigoDevNumber" in items: 					self.workOnRegularMessage(items)

			elif "page" in items and items["page"] == "httpAction":	self.workOnActionMessage(items)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, " data:{}".format(items) )
		return

####-------------------------------------------------------------------------####
	def workOnRegularMessage(self, items):
		try:
			ipNumber = ""
			if "ipNumber" in items: ipNumber = items["ipNumber"]
			else:					ipNumber = ""
			if ipNumber in self.ignoredIPNumbers:
				if self.decideMyLog("Polling"): self.indiLOG.log(10, "queue checking devid:{};  IP#:{} rejected in ignore list".format( items["shellyIndigoDevNumber"] , ipNumber) )
				return
			# thhis is message from myself, for testing can be ignored
			if ipNumber == self.HTTPlisternerTestIP:
				return

			newDeviceCreated = False
			# no indigo dev number, must be new
			if items["shellyIndigoDevNumber"]  == 0:
				data = items["data"]
				self.indiLOG.log(10, "execUpdate checking for new device received, ipNumber:{}; data:{} ".format( ipNumber, data) )
				devIdFound = 0
				if "device" in data and "mac" in data["device"]: MAC = data["device"]["mac"]
				elif "mac" in data: MAC = data["mac"] # gen2 /shelly
				else: MAC = ""
				MAC = MAC.replace(":","").upper()

				# do we have a device with that ip#, do not use child, at this point we need the host/ parent
				for devId in list(self.SHELLY):
					if self.SHELLY[devId]["ipNumber"] == ipNumber and not self.SHELLY[devId]["isChild"]:
						items["shellyIndigoDevNumber"] = devId
					if MAC != "" and MAC == self.SHELLY[devId]["MAC"].replace(":","").upper():
						devIdFound =  devId

				# did the ip number change? if so fix
				if devIdFound > 0:
					if items["shellyIndigoDevNumber"] != devIdFound:  # ip number changed
						dev = indigo.devices[devIdFound]
						self.indiLOG.log(10, "execUpdate dev: {} IPNUMBER has changed ..  new IP#:{}, old IP#:{}".format(devIdFound, ipNumber, self.SHELLY[devIdFound]["ipNumber"]))
						self.changeIpNumber(dev, self.SHELLY[devIdFound]["ipNumber"], ipNumber)
						items["shellyIndigoDevNumber"] = devIdFound
						dev = indigo.devices[devIdFound]

				# is the device enabled in indigo?
				doNotCreate = False
				if items["shellyIndigoDevNumber"] == 0:
					for dd in indigo.devices.iter(self.pluginId):
						if dd.address == ipNumber:
							if not dd.enabled:
								self.indiLOG.log(10, "execUpdate shellyIndigoDevNumber ==0, .. dev:{}  is disabled, will NOT create new one;  ipNumber:{}".format(dd.name, ipNumber))
							else:
								self.indiLOG.log(10, "execUpdate .. msg dev:{}  is unexpected message, will NOT create new one; ipNumber:{}, data:{}".format(dd.name, ipNumber, data))
							doNotCreate = True

						#self.renewShelly(dd)
					if doNotCreate: return

					if "device" not in data and data.get("gen", 1) < 2:
						self.indiLOG.log(30, "execUpdate  new dev ipnumber:{}, sending request for settings, not enough info:{}".format(ipNumber, items) )
						self.addToShellyPollerQueue(0, "settings", now=True, calledFrom="workOnRegularMessage1")
						return

					items["shellyIndigoDevNumber"]   = self.createParentShellyDevice(items["data"], ipNumber)
					newDeviceCreated = True
					self.nextIPSCAN = ""

					# could not createa new device, ignore .. need to fix later
					if items["shellyIndigoDevNumber"] == 0:
						return


			# deive ok, fill device states etc
			if items["shellyIndigoDevNumber"]  > 0:
				dev = indigo.devices[items["shellyIndigoDevNumber"] ]
				if "page" in items:
					if items["page"] == "settings":
						self.SHELLY[dev.id]["lastMessage-settings"] = items["data"]
						self.fillShellyDeviceStates( items["data"], dev, items["page"], ipNumber )
					elif items["page"] == "status":
						self.SHELLY[dev.id]["lastMessage-status"] = items["data"]
						self.checkIfExtSensorDevicesnNeedToBeCreated(items["data"], dev, ipNumber)
						self.fillShellyDeviceStates( items["data"], dev, items["page"], ipNumber )
					else: # there was an action get the whole dataset
						self.addToShellyPollerQueue(items["shellyIndigoDevNumber"] , "status", now=True, calledFrom="workOnRegularMessage2")
				if newDeviceCreated:
					self.addToShellyPollerQueue(items["shellyIndigoDevNumber"] , "status", now=True, calledFrom="workOnRegularMessage3")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, " data:{}".format(items) )

####-------------------------------------------------------------------------####
	def workOnActionMessage(self, items):
		try:
			#{"ipNumber":192.168.1.x, "page":"httpAction", "data":{"path": {'path': '/?data&hum=33&temp=15.25'},}
			if self.decideMyLog("HTTPlistener"): self.indiLOG.log(10, "workOnActionMessage queue page item present items:{}".format(items) )
			if "ipNumber" not in items:
				return
			ipNumber = items["ipNumber"]
			if ipNumber in self.ignoredIPNumbers: return

			if ipNumber == self.HTTPlisternerTestIP:
				# reset open channel queue
				self.SHELLY[0]["ipNumber"] = ""
				self.testHTTPsuccess = time.time() + 100
				if self.decideMyLog("HTTPlistener"): self.indiLOG.log(10, "http listener self test received .. ok" )
				return

			# bad data check, just a save gurad should not be the case
			if "data" not in items: return
			data       = items["data"]["path"]
			found      = False
			devIdFound = 0
			for devId in list(self.SHELLY):
				if self.SHELLY[devId]["isChild"]: continue
				if self.SHELLY[devId]["ipNumber"] == ipNumber:
					try:
						dev = indigo.devices[devId]
						devIdFound = devId
						found = True
						break
					except: continue

			if found:
				self.fillShellyDeviceStates( items["data"]["path"], dev, items["page"], ipNumber )
				self.SHELLY[devIdFound]["now"] = True
				self.addToShellyPollerQueue(devIdFound, "settings", calledFrom="workOnActionMessage1")
				self.addToShellyPollerQueue(devIdFound, "status", calledFrom="workOnActionMessage2")


			if not found:
				## get full description to trigger dev generation
				doNotCreate = False
				for dd in indigo.devices.iter(self.pluginId):
					if dd.address == ipNumber:
						if not dd.enabled:
							self.indiLOG.log(10, "execUpdate .. dev:{}  is disabled, will NOT create new one; ipNumber:{}, data:".format(dd.name, ipNumber, data))
							doNotCreate = True
						else:
							self.indiLOG.log(10, "execUpdate .. dev:{}  httpAction has unexpected message,from ipNumber:{}, sending status request data:{}".format(dd.name, ipNumber, data))
				if doNotCreate: return
				self.indiLOG.log(10, "execUpdate ..   httpAction has unexpected message,from ipNumber:{}, sending settings request;  data received:{}".format(ipNumber, data))
				self.initShelly(0, "", ipNumber, startPoller=True)
				self.addToShellyPollerQueue(0, "settings", calledFrom="workOnActionMessage3")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, " data:{}".format(items) )
		return





####-------------------------------------------------------------------------####
	def changeIpNumber(self, dev, oldIP, ipNumber):
		try:
			self.SHELLY[dev.id]["ipNumber"] = ipNumber
			props = dev.pluginProps
			props["ipNumber"] = ipNumber
			props["address"] = ipNumber
			dev.replacePluginPropsOnServer(props)
			if int(props["parentIndigoId"]) >0:
				children = json.dumps(props["children"])
				deviceTypeId = dev.deviceTypeId
				childDevs, devNos = self.getChildDevices(children)
				for childDev in childDevs:
					self.SHELLY[childDev.id]["ipNumber"] = ipNumber
					childProps = childDev.pluginProps
					childProps["ipNumber"] = ipNumber
					childProps["address"] = ipNumber
					childDev.replacePluginPropsOnServer(childProps)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, " dev:{}, ip# {} --> {}".format(dev.name, oldIP, ipNumber) )
		return


###-------------------------------------------------------------------------####
###-------------------------------------------------------------------------####
###-------------------------------------------------------------------------####
###----------------------  create new devs    ------------------------------####
###-------------------------------------------------------------------------####
###-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####
	def checkIfExtSensorDevicesnNeedToBeCreated(self, data, parentDev, ipNumber):
		try:

			# have we got an external addon device in data?
			extDeviceTypeDevType = []
			extDeviceTypeData = []
			for extChildType in _emptyProps[parentDev.deviceTypeId]["childTypes_Sensors"]:

				if extChildType  not in data: continue
				if  type(data[extChildType]) != type({}): continue
				extDeviceTypeDevType.append(extChildType)
				extDeviceTypeData.append(data[extChildType])
			if extDeviceTypeDevType == []: return

			# yes
			#  check if already exists
			# we should have this:
			# 	children ={"ext_temperature":{"1":12345,"2":234345,"3":48484}
			# this we get
			# extDeviceTypeData =[{"1":{tC:45..},"3":{"tC":22}}, ..]
			# extDeviceTypeFound =["ext_temperature","ext_Humidity", ..]

			if self.SHELLY[parentDev.id]["isParent"]:
				children = self.SHELLY[parentDev.id]["children"]
			else:
				children = {}

			# toBeCreated ={ "type":{"1":{tC:45..},"3":{"tC":22}}}
			toBeCreated = {}
			for nn in range(len(extDeviceTypeDevType)):
				extDevType = extDeviceTypeDevType[nn]
				toBeCreated[extDevType] = copy.copy(extDeviceTypeData[nn])
				for devNo  in extDeviceTypeData[nn]:
					if (extDevType in children and devNo in children[extDevType]) or not self.childWanted(parentDev.pluginProps, extDevType, devNo):
						del toBeCreated[extDevType][devNo]
				if toBeCreated[extDevType] == {}: del toBeCreated[extDevType]

			# any children, if not we are done
			if toBeCreated == {}: return

			self.indiLOG.log(10, "external sensors toBeCreated: {}".format(toBeCreated))

			# we have to create new child devices
			baseName = parentDev.name
			parentProps = parentDev.pluginProps
			parentIndigoId = parentDev.id
			nameX = "-sensor-99"
			for devTypeId in toBeCreated:
				if toBeCreated[devTypeId] =={}: continue
				for nn in toBeCreated[devTypeId]:
					devNo = nn
					devNoText = str(int(nn)+1)
					nameX = "-"+devTypeId+"-"+devNoText
					props = self.initDevProps(devTypeId, self.SHELLY[parentIndigoId]["MAC"], ipNumber)
					props["parentIndigoId"] =  parentIndigoId
					props["isChild"]	=  True
					props["devNo"]		=  str(devNo) # this can be  1/2/3
					description = "Hosted by {}".format( parentIndigoId )
					self.indiLOG.log(10, "trying to create new SHELLY device,  name:{}, ipNumber:{}".format((baseName+nameX), ipNumber))
					try:
						indigo.devices[baseName+nameX]
						self.indiLOG.log(10, "... device, already exist, disabled? name:{}".format((baseName+nameX)))
						for dd in indigo.devices.iter(self.pluginId):
							self.renewShelly(dd)
						nameX += "_r_"+str(int(time.time()))
						self.indiLOG.log(10, "... changing name to: {}".format((baseName+nameX)))
					except: pass

					devChild = indigo.device.create(
						protocol		= indigo.kProtocol.Plugin,
						address			= ipNumber,
						name			= baseName+nameX,
						description		= description,
						pluginId		= self.pluginId,
						deviceTypeId	= devTypeId,
						folder			= self.indigoFolderId,
						props			= props
						)
					self.indiLOG.log(20, "created new device: {}, type:{}, ip#:{}".format(devChild.name, devTypeId, ipNumber))
					if devTypeId not in children: children[devTypeId]={}
					children[devTypeId][devNo] = devChild.id
					devChild.updateStateOnServer("sensorNo",devNoText)
					self.initTypedStates(devChild)
					devChild.updateStateOnServer("created",datetime.datetime.now().strftime(_defaultDateStampFormat))
					devChild.updateStateOnServer("MAC",self.SHELLY[parentDev.id]["MAC"])
					self.initShelly(devChild, self.SHELLY[parentDev.id]["MAC"], ipNumber, deviceTypeId=devTypeId, startPoller=False )
					devChild.updateStateOnServer("created",datetime.datetime.now().strftime(_defaultDateStampFormat))
					self.SHELLY[devChild.id]["isChild"] = True
			parentProps["children"] = json.dumps(children)

			self.SHELLY[parentIndigoId]["children"] = children
			self.SHELLY[parentIndigoId]["isParent"] = True
			parentProps["children"] = json.dumps(children)
			parentProps["isParent"] = True
			parentDev.replacePluginPropsOnServer(parentProps)
			parentDev = indigo.devices[parentIndigoId]
			parentDev.description =  "Host of ..."
			parentDev.replaceOnServer()


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, " data:{}".format(data) )
		return

####-------------------------------------------------------------------------####
	def createParentShellyDevice(self, data, ipNumber ):
		try:
			devId = 0
			gen2Children = None

			if "device"  in data:
					deviceTypeId = data["device"]["hostname"]
					useDevType   = deviceTypeId.rsplit("-", 1)[0]
					useDevType   = _gen1TypeAlias.get(useDevType, useDevType)
					if useDevType == "shellyswitch25" and "mode" in data and data["mode"] == "roller":
						useDevType  += "-roller"
					if useDevType.find("shellydw") !=-1:
						useDevType  = "shellydw"

					MAC    = data["device"]["mac"]
			elif data.get("gen", 1) >= 2 and "id" in data and "mac" in data:
					useDevType   = data["id"].rsplit("-", 1)[0]
					MAC    = data["mac"]
					# the status tells which parts the device has: number of children, type for device ids we do not know
					gen2Status, retCode = self.execShellySend(ipNumber, "rpc/Shelly.GetStatus")
					if retCode != "0" or not isinstance(gen2Status, dict) or "sys" not in gen2Status:
						# error answer ({"code":..,"message":..}, eg right after a reboot): try the component list
						if isinstance(gen2Status, dict) and "message" in gen2Status:
							self.indiLOG.log(20, "ip# {} gen2 device {} Shelly.GetStatus answered: {} {}, trying Shelly.GetComponents".format(ipNumber, data["id"], gen2Status.get("code",""), gen2Status.get("message","")))
						gen2Status, retCode = self.gen2FetchComponents(ipNumber)
						if retCode != "0" or not isinstance(gen2Status, dict) or "message" in gen2Status: gen2Status = {}
					if "charger" in "{}".format(data.get("app", "")).lower() or useDevType in _gen2EvChargerIds:
						useDevType = "shellyevcharger" # its parts are virtual components, Shelly.GetStatus only shows service:0
					if useDevType not in _emptyProps or _emptyProps[useDevType].get("gen", 1) < 2:
						useDevType = self.gen2TypeFromStatus(gen2Status)
					if useDevType == "":
						self.indiLOG.log(30, "ip# {} gen2 device {} (app:{}, model:{}) not supported yet, components:{}".format(ipNumber, data["id"], data.get("app",""), data.get("model",""), sorted(gen2Status)))
						return 0
					gen2Children = self.gen2ChildList(useDevType, gen2Status)
			else: return 0

			self.indiLOG.log(10, "==> create ShellyDevice for {}, deviceTypeId:{}".format(ipNumber, useDevType) )


			for devId in list(self.SHELLY):
				if devId == 0: continue
				if self.SHELLY[devId]["ipNumber"] == ipNumber and self.SHELLY[devId]["devTypeId"] == useDevType:
					self.indiLOG.log(30, "ip# {} already exists devID: {}".format(ipNumber, devId))
					return 0


			props = self.initDevProps(useDevType, MAC, ipNumber)
			if props == {}:
				self.indiLOG.log(30, "ip# {} can not create dev with type: {}".format(ipNumber, useDevType))
				return 0
			name_Parent = "shelly_"+ipNumber
			if _emptyProps[useDevType]["childTypes_SplitDevices"] == []:
				description = ""
			else:
				description = "Host of ..."
				props["isParent"] = True
			if useDevType == "shellyswitch25-roller" and "mode" in data and data["mode"] == "roller":
				description = "On=close=100%"

			try:
				try:
					indigo.devices[name_Parent]
					self.indiLOG.log(10, "trying to create new SHELLY device, already exist, disabled? name:{}, ipNumber:{}".format(name_Parent, ipNumber))
					for dd in indigo.devices.iter(self.pluginId):
						self.renewShelly(dd)
					name_Parent += "_r_"+str(int(time.time()))
					self.indiLOG.log(10, "... changing name to: {}".format((name_Parent)))
				except: pass

				props["devNo"]   	=  "0"
				devParent = indigo.device.create(
					protocol		= indigo.kProtocol.Plugin,
					address			= ipNumber,
					name			= name_Parent,
					description		= description,
					pluginId		= self.pluginId,
					deviceTypeId	= useDevType,
					folder			= self.indigoFolderId,
					props			= props
					)
				self.initShelly(devParent, MAC, ipNumber, deviceTypeId=useDevType, init=True)
				devParent.updateStateOnServer("MAC",MAC)
				self.initTypedStates(devParent)
				devParent.updateStateOnServer("created",datetime.datetime.now().strftime(_defaultDateStampFormat))
				self.addToPushConfigToShellyDeviceQueue(devParent.id)
				self.indiLOG.log(20, "created new device: {}, type:{}, ip#:{}".format(devParent.name, useDevType, ipNumber))
				devId = devParent.id
				self.autoPushMqtt(devId)
				if self.gen2HasWebhooks(devId):
					threading.Thread(name=u'self.webhookPush', target=self.gen2PushWebhooksThread, args=(devId,), daemon=True).start()

			except Exception:
				self.indiLOG.log(40, "", exc_info=True)
				self.indiLOG.log(40, "name:{}, props:{}, ipNumber:{}, description:{}, deviceTypeId:>>{}<<\n ".format(name_Parent, props, ipNumber,description, useDevType))
				return 0

			#now create regular splitoff childs if needed
			if useDevType != "shellyswitch25-roller":
				self.createShellyChildDevice( devParent, useDevType, MAC, ipNumber, name_Parent, childList=gen2Children)


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data:{}".format(data))
		return devId


####-------------------------------------------------------------------------####
	def createShellyChildDevice(self, devParent, useDevType, MAC, ipNumber, name_Parent, childList=None):
		try:
			devNo = 0
			children = self.SHELLY[devParent.id]["children"]
			if childList is None: childList = _emptyProps[useDevType]["childTypes_SplitDevices"]
			typeNo = {}
			created = 0
			for childType in childList:
				devNo += 1
				typeNo[childType] = typeNo.get(childType, 0) + 1
				if not self.childWanted(devParent.pluginProps, childType, typeNo[childType]): continue # option in the parent device edit
				if str(typeNo[childType]) in children.get(childType, {}): continue # already exists
				created += 1
				props = self.initDevProps(childType, MAC, ipNumber)
				description = "Hosted by {}".format(devParent.id)
				props["isChild"] = True
				props["parentIndigoId"] = devParent.id
				name = "{}-{}-{}".format(name_Parent, childType, devNo)
				props["devNo"]   	=  str(devNo) # this can be 1/2/3/4/5 eg shell25 has 1, EM has 2 EM3 has 3 pro has 3
				self.indiLOG.log(20, "creating: name:{}, props:{}, ipNumber:{}, description:{}, childType:>>{}<<\n ".format(name, props, ipNumber,description, childType))
				devChild = indigo.device.create(
					protocol		= indigo.kProtocol.Plugin,
					address			= ipNumber,
					name			= name,
					description		= description,
					pluginId		= self.pluginId,
					deviceTypeId	= childType,
					folder			= self.indigoFolderId,
					props			= props
					)
				self.initShelly(devChild, MAC, ipNumber, deviceTypeId=childType, startPoller=False )
				devChild.updateStateOnServer("childNo",devNo)
				devChild.updateStateOnServer("MAC",MAC)
				self.initTypedStates(devChild)
				devChild.updateStateOnServer("created",datetime.datetime.now().strftime(_defaultDateStampFormat))
				self.indiLOG.log(20, "created new device: {}, type:{}, ip#:{}".format(devChild.name, childType, ipNumber))

				# finish parent setup
				if childType not in children: children[childType] ={}
				children[childType][str(typeNo[childType])] = devChild.id
			if created == 0: return
			parentProps = devParent.pluginProps
			parentProps["isParent"] = True
			parentProps["children"] = json.dumps(children)
			devParent.replacePluginPropsOnServer(parentProps)
			self.SHELLY[devParent.id]["isParent"] = True
			self.SHELLY[devParent.id]["children"] = children


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return


####-------------------------------------------------------------------------####
	def initDevProps(self, deviceTypeId, MAC, ipNumber):
		props = {}
		try:
			props		   					= copy.copy(_emptyProps[deviceTypeId]["props"])
			props["MAC"] 					= MAC
			props["ipNumber"] 				= ipNumber

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "devTypeId: {}".format(deviceTypeId))

		return props


####-------------------------------------------------------------------------####
	def initShelly(self, dev, MAC, ipNumber, deviceTypeId="", startPoller=True, init=False):
		try:

			if dev == 0: useDevId = True
			else:		 useDevId = False
			if useDevId:
				devId = 0
			else:
				devId = dev.id
				props = dev.pluginProps

			if devId not in self.SHELLY: self.SHELLY[devId]					= copy.copy(_emptyShelly)
			if startPoller and self.SHELLY[devId]["queue"] ==0:
				self.SHELLY[devId]["queue"]									= Queue.Queue()
				self.SHELLY[devId]["push"]									= {}
			self.SHELLY[devId]["MAC"] 										= MAC
			self.SHELLY[devId]["ipNumber"] 									= ipNumber.strip()
			if "pushIdActive" not in self.SHELLY[devId]:
				self.SHELLY[devId]["pushIdActive"] 							= "empty"
			self.SHELLY[devId]["deviceEnabled"] 							= True
			self.SHELLY[devId]["devTypeId"] 								= deviceTypeId
			if not self.SHELLY[devId]["isChild"] and startPoller:			self.startShellyDevicePoller("start", shellySelect=devId)
			if "lastRequestedPush" not in self.SHELLY[devId]:				self.SHELLY[devId]["lastRequestedPush"] = 0
			if startPoller:													self.startGen2WsListener(devId)
			if init or "started" not in self.SHELLY[devId]["lastSuccessfullConfigPush"]:
				self.indiLOG.log(20, "resetting config push initShelly for devid:{:15}".format(dev.id) )
				self.SHELLY[devId]["lastSuccessfullConfigPush"] = {"started":-10,"finished":-10}


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)

		return


####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####
####---------------------fill devices with info from shell-------------------####
####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####
	def fillShellyDeviceStates(self, data, dev, page, ipNumber):


		if page not in ["settings","status","init","httpAction"]: return

		try:
			if self.SHELLY[dev.id]["isParent"]:
				children = self.SHELLY[dev.id]["children"]
			else:
				children = {}

			if self.isGen2(dev.id):
				if page == "httpAction":
					self.gen2HttpAction(dev, data)
					self.executeUpdateStatesDict()
					return
				self.fillGen2Status(data, dev, page)
				self.executeUpdateStatesDict()
				return

			if "device" in data:
				deviceTypeId = data["device"]["hostname"].rsplit("-", 1)[0]
				if deviceTypeId.find("shellydw") >-1: deviceTypeId = "shellydw"

			else:
				deviceTypeId = dev.deviceTypeId
			if deviceTypeId == "shellyswitch25":
				if "mode" in data and data["mode"] == "roller":
					if deviceTypeId.find("+roller") ==-1:
						deviceTypeId = "shellyswitch25-roller"


			if page == "httpAction":
				self.fillHTTPactionData(data, dev)
				self.executeUpdateStatesDict()
				self.addToShellyPollerQueue(dev.id, "status", calledFrom="fillShellyDeviceStates")

				return


			self.fillExternalSensors(data, dev, children)

			self.fillLight(data, dev)

			self.fillSHWT( data, dev)

			self.fillSHSK( data, dev)

			self.fillSHGAS( data, dev)

			self.fillshellydw( data, dev)

			self.fillshellyMotion( data, dev)

			self.executeUpdateStatesDict()

			# now for devices with children
			devs, devNos = self.getChildDevicesPadded(children, dev)

			if len(devs) ==0: devs = [dev, dev]
			else:
				dev0 = [dev]
				dev0.extend(devs)
				devs = dev0

			self.fillInputs(data, devs )

			self.fillRelays(data, devs)

			self.fillRollers(data, devs)

			self.filleMeters(data, devs)

			self.fillMeters(data, devs)

			self.fillThermostat(data, devs)



			if devs[0].id == devs[1].id: devs=[dev]

			for devNo in range(len(devs)):
				devX  = devs[devNo]
				if devX.id == 0: continue # child not created, option in the parent device edit

				if self.fillbasicProps(data, devX, devNo):
					devX = indigo.devices[devX.id]

				# for ext sensors dont fill with internal tmp sensor data, has same data
				if "ext_temperature" != devX.deviceTypeId:
					if "tmp" in data: devX = self.fillSensor(devX, data, "tmp", "Temperature")
				if "ext_humidity" != devX.deviceTypeId:
					if "hum" in data: devX = self.fillSensor(devX, data, "hum", "Humidity")


				for tProp in ["overtemperature","overload"]:
					if tProp in devX.states and tProp in data:
						self.addToStatesUpdateDict(str(devX.id), tProp, data[tProp])

				if "sensors" in data:
					for tProp in ["temperature_threshold","humidity_threshold"]:
						if tProp in data["sensors"] and tProp in dev.states:
							self.addToStatesUpdateDict(str(devX.id),tProp, data["sensors"][tProp])

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data:{}".format(data))

		self.executeUpdateStatesDict()
		return

####-------------------------------------------------------------------------####
####  this is called when the device sends an action triggered by button, inputs, or temp/hum changes
####-------------------------------------------------------------------------####
	def fillHTTPactionData(self, data, dev):
		try:
			self.SHELLY[dev.id]["lastMessage-Http"] = data
			if self.decideMyLog("HTTPlistener"):self.indiLOG.log(10, "doHTTPactionData {}, id:{}, devType:{},  data: {}".format(self.SHELLY[dev.id]["ipNumber"],dev.id, dev.deviceTypeId ,data) )
			if dev.deviceTypeId.split("-")[0] not in _definedShellyDeviceswAction: return

			children = self.SHELLY[dev.id]["children"]
			devs, devNos = self.getChildDevicesPadded(children, dev)
			devs = [dev] + devs # indexes start w 1 for input ....
			if self.decideMyLog("HTTPlistener"):self.indiLOG.log(10, "doHTTPactionData  .. len(devs):{}, devNos:{}, children:{}".format(len(devs), devNos, children) )

			## eg data&hum=55&temp=33.7
			## eg ?onOffState=0 or 1
			## eg data?input=short/double_short/triple_short/long
			## /input_1=off or /?input_1=off ..
			dst = datetime.datetime.now().strftime(_defaultDateStampFormat)

			## this makes it indendent of data format can have a / or ?  and strip first&
			posQ = data.find("/")
			if posQ >-1: data = data[posQ+1:]
			posQ = data.find("?")
			if posQ >-1: data = data[posQ+1:]
			posQ = data.find("?")
			if posQ >-1: data = data[posQ+1:]

			useDev = dev
			devNo = 0
			if self.decideMyLog("HTTPlistener"):self.indiLOG.log(10, "doHTTPactionData  ..  data after: {}<".format(data) )
			TRIGGERS = []
			if True:
				cmd = data.split("&")
				for item in cmd:
					if len(item) < 1: continue
					x = item.split("=")  # eg input=on; input_1=on; "onOffState=1; "onOffState_1=1 ==> x=["input","on",True]; x=["input_1","on",True]
					if len(x) == 2:
						x.append(True)
						if   x[0] == "hum":   x[0] = "Humidity"
						elif x[0] == "temp":  x[0] = "Temperature"

						elif x[0].find("onOffState") == 0:
							if   x[1] == "1": x[1] = True
							elif x[1] == "0": x[1] = False
							if x[0].find("_") >-1:
								xxx = x[0].split("_") # for devices w 2 buttons onOfstate + onOfstate_1
								devNo = int(xxx[1])
								x[0] = xxx[0]
								useDev = devs[devNo]
							x[0] = "onOffState"

						elif x[0].find("action") == 0:
							x[2] = True

						elif x[0].find("alarm") == 0:
							pass


						elif x[0].find("action") == 0:
							if  x[1] == "button":
								x[2] = dst


						elif x[0].find("input") == 0:# input=on; input_1=on;
							for inputType in [["1","on","input"],["0","off","input"],["short",dst,"input_short"],["short_double",dst,"input_short_double"],["short_triple",dst,"input_short_triple"],["long",dst,"input_long"],["long_short",dst,"input_long_short"],["short_long",dst,"input_short_long"]]:
								if x[1] == inputType[0]:
									if x[0].find("_") >-1:
										xxx = x[0].split("_")# for devices w 2+ buttons input + input_1 + input_2
										devNo = int(xxx[1])
										x[0] = xxx[0]
										useDev = devs[devNo]
									x[1] = inputType[1]
									x[0] = inputType[2]
									break

						elif x[0] not in useDev.states: # x=["input_1","on",True] ==> x=["input","on",True]
							if x[0].split("_")[0] in useDev.states:
								x[0] = x[0].split("_")[0]
							else: x[2] = False

						else:
							pass

						TRIGGERS.append(x)
					else:
						pass
						# TRIGGERS.append({"cmd":item})
				if self.decideMyLog("HTTPlistener"):self.indiLOG.log(10, "doHTTPactionData {}  devType:{}  TRIGGERS:{}".format(self.SHELLY[dev.id]["ipNumber"], useDev.deviceTypeId , TRIGGERS) )
			else:
				return

			devID = str(useDev.id)
			deviceTypeId = useDev.deviceTypeId.split("-")[0]

			if deviceTypeId == "shellyflood":
				# data:= {'path': >>> '/data?temp=32.62&flood=1&batV=2.83'}<<<
				for trigger in TRIGGERS:
					if trigger[0] == "Temperature" and len(devs) > 1 and devs[1].id != 0: # goes to the child dev. the sensor sleeps most of the time, a status poll after the report often gets no answer
						self.SHELLY[devs[1].id]["tempUnits"] = self.SHELLY[dev.id].get("tempUnits", "C")
						self.fillbasicProps({}, devs[1], 1)
						self.fillSensor(devs[1], {"Temperature": trigger[1]}, "Temperature", "Temperature")

					if trigger[0] == "flood":
						if trigger[1] == "1" and dev.states["Flood"] != "FLOOD":
							self.addToStatesUpdateDict(devID, "Flood", "FLOOD" )
							self.addToStatesUpdateDict(devID, "onOffState", True)
							if "previousAlarm" in dev.states and "lastAlarm" in dev.states:
								self.addToStatesUpdateDict(dev.id, "previousAlarm", dev.states["lastAlarm"])
							self.addToStatesUpdateDict(devID, "lastAlarm", dst)
							useDev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped)
							self.SHELLY[useDev.id]["lastAlarm"] = time.time()

						if trigger[1] == "0" and dev.states["Flood"] == "FLOOD":
							self.addToStatesUpdateDict(devID, "Flood", "dry" )
							self.addToStatesUpdateDict(devID, "onOffState", False)
							useDev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn) # green
							self.SHELLY[useDev.id]["lastAlarm"] = time.time()

			elif deviceTypeId.find("shellyht") >-1:
				# data:= /data?&hum=49&temp=29.00
				for trigger in TRIGGERS:
					if trigger[0] == "Temperature":
						self.fillSensor(useDev, {"Temperature": trigger[1]}, "Temperature", "Temperature")

					if trigger[0] == "Humidity": # it goes to the child dev (devNo =1)
						self.fillSensor(devs[1], {"Humidity": trigger[1]},    "Humidity",    "Humidity")


			elif deviceTypeId.find("shellymotionsensor") >-1:
				for trigger in TRIGGERS:
					if trigger[0] == "motion":
						self.addToStatesUpdateDict(devID, "previousMotionTrigger",		dev.states["lastMotionTrigger"])
						self.addToStatesUpdateDict(devID, "lastMotionTrigger", 			dst)
						if x[1] == "on":
							self.addToStatesUpdateDict(devID, "motionTrigger",			True,								"Motion")
							if not dev.states["onOffState"]:
								self.addToStatesUpdateDict(devID, "onOffState", 		True,								"Motion",	force="ui")
							dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensorTripped)

						else:
							dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensor)
							self.addToStatesUpdateDict(devID, "onOffState", 			False,								"off",		force="ui")
							self.addToStatesUpdateDict(devID, "motionTrigger",			False,								"off")

					if trigger[0] == "tamper": # temaper overwrites motion ui value
						if x[1] == "on":
							self.addToStatesUpdateDict(devID, "tamperTrigger",			True,								"Tamper")
							self.addToStatesUpdateDict(devID, "onOffState",				True,								"Tamper",	force="ui")
							self.addToStatesUpdateDict(devID, "previousTamperTrigger",	dev.states["lastTamperTrigger"])
							self.addToStatesUpdateDict(devID, "lastTamperTrigger", 		dst)
							dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensorTripped)

						else:
							self.addToStatesUpdateDict(devID, "tamperTrigger",			False,								"no")
							if dev.states["motionTrigger"]:
								self.addToStatesUpdateDict(devID, "onOffState",			True,								"Motion",	force="ui")
							else:
								self.addToStatesUpdateDict(devID, "onOffState",			False,								"off",		force="ui")
								dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensor)

					if trigger[0] == "bright":
						self.addToStatesUpdateDict(devID, "previousBrightTrigger",		dev.states["lastBrightTrigger"])
						self.addToStatesUpdateDict(devID, "lastBrightTrigger",			dst)

					if trigger[0] == "dark":
						self.addToStatesUpdateDict(devID, "previousDarkTrigger",		dev.states["lastDarkTrigger"])
						self.addToStatesUpdateDict(devID, "lastDarkTrigger",			dst)

					if trigger[0] == "twilight":
						self.addToStatesUpdateDict(devID, "previousTwilightTrigger", 	dev.states["lastTwilightTrigger"])
						self.addToStatesUpdateDict(devID, "lastTwilightTrigger",		dst)



			elif deviceTypeId.find("shellysmoke") >-1:
				for trigger in TRIGGERS:
					if trigger[0] == "smoke":
						if "previousAlarm" in dev.states and "lastAlarm" in dev.states:
							self.addToStatesUpdateDict(devID, "previousAlarm", dev.states["lastAlarm"])
						self.addToStatesUpdateDict(devID, "lastAlarm", dst)
						self.addToStatesUpdateDict(devID, "Alarm",     x[1])

					if    x[1] == "off": dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn)
					else: 				 dev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped)


			elif deviceTypeId.find("shellygas") >-1:
				for trigger in TRIGGERS:
					if trigger[0] == "alarm":
						if "previousAlarm" in dev.states and "lastAlarm" in dev.states:
							self.addToStatesUpdateDict(devID, "previousAlarm", dev.states["lastAlarm"])
						self.addToStatesUpdateDict(devID, "lastAlarm", dst)
						self.addToStatesUpdateDict(devID, "Alarm",     x[1])

					if    x[1] == _alarmStates[0]: dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn)
					elif  x[1] == _alarmStates[1]: dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOff)
					elif  x[1] == _alarmStates[2]: dev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped)
					else: 						   dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOff)


			elif deviceTypeId == "shellytrv":
				# trv: valve_open / valve_close action -> /?valveState=open or closed, the status poll after it updates valvePosition
				for trigger in TRIGGERS:
					if trigger[0] == "valveState":
						self.addToStatesUpdateDict(devID, "valveState", trigger[1])
						self.addToStatesUpdateDict(devID, "lastValveChange", dst)
						self.addToStatesUpdateDict(devID, "action_from_device", "valve_"+("open" if trigger[1] == "open" else "close"))

			elif deviceTypeId in ["shellydw","shellydw2"]:
				# onOffState = open. action urls: close_url -> onOffState=0, open_url -> onOffState=1, dark_url / twilight_url -> action=darkOpen / twilightOpen
				now = datetime.datetime.now().strftime(_defaultDateStampFormat)
				for trigger in TRIGGERS:
					isOpen = None
					if   trigger[0] == "action" and trigger[1] == "close":			isOpen = False
					elif trigger[0] == "action" and trigger[1] == "darkOpen":		isOpen = True; self.addToStatesUpdateDict(devID, "darkOpen", now)
					elif trigger[0] == "action" and trigger[1] == "twilightOpen":	isOpen = True; self.addToStatesUpdateDict(devID, "twilightOpen", now)
					elif trigger[0] == "action" and trigger[1] == "vibration":		self.addToStatesUpdateDict(devID, "vibration", "YES")
					elif trigger[0].find("onOffState") == 0:
						isOpen = trigger[1] is True
						if isOpen: self.addToStatesUpdateDict(devID, "dayOpen", now)
					if isOpen is None: continue
					if not isOpen: self.addToStatesUpdateDict(devID, "closedTriggered", now)
					self.addToStatesUpdateDict(devID, "state", "open" if isOpen else "close")
					self.fillSwitch(useDev, {"onOffState":isOpen}, "onOffState", uiValue="open" if isOpen else "closed")

			## cover the rest of the defined devices w actions reporting
			if deviceTypeId in _definedShellyDeviceswAction:
				for trigger in TRIGGERS:
					if self.decideMyLog("HTTPlistener"):						self.indiLOG.log(10, "doHTTPactionData   trigger:{}".format(trigger) )

					if trigger[0].find("onOffState") == 0:						self.fillSwitch( useDev, {trigger[0]:trigger[1]}, trigger[0])

					if trigger[0].find("state")  == 0 and trigger[1]=="open":	self.fillSwitch( useDev, {"onOffState":True}, "onOffState")

					if trigger[0].find("state")  == 0 and trigger[1]=="close": 	self.fillSwitch( useDev, {"onOffState":False}, "onOffState")

					if trigger[0].find("action") == 0 and trigger[1]=="button" and trigger[2] == "date":
																				self.addToStatesUpdateDict(devID, "input", dst)

					# rest of simple defined dev/states and input etc
					if trigger[0] in dev.states:								self.addToStatesUpdateDict(devID, trigger[0], trigger[1]) # this does "input" etc




			# missing or wrong
			else:
				self.indiLOG.log(10, "doHTTPactionData {};  not supported message:{}".format(self.SHELLY[dev.id]["ipNumber"], data) )

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "len(devs):{}".format(len(devs)))
		return





####-------------------------------------------------------------------------####
	def fillbasicProps(self, data, dev, devNo):
		try:
			devID = str(dev.id)
			renew = False

			if dev.deviceTypeId not in _externalSensorDevTypes: #this info is handled in fillExternalSensors
				self.SHELLY[dev.id]["lastMessageFromDevice"]  = time.time()
				if True:															self.addToStatesUpdateDict(str(dev.id),"lastMessageFromDevice", 	datetime.datetime.now().strftime(_defaultDateStampFormat))
				if dev.deviceTypeId in _onlineOnOffDevTypes and dev.states.get("onOffState", True) is not True:
					self.addToStatesUpdateDict(devID, "onOffState", True)
					dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOn)
				if "expired" 	 in dev.states:
					if dev.states["expired"].find("-") == -1: 						self.addToStatesUpdateDict(devID, "expired", 						"no" )
					elif dev.states["expired"].find("no") == -1:
						self.addToStatesUpdateDict(devID, "expired", "no, last expired: {}".format(dev.states["expired"]) )
						if dev.deviceTypeId in _noOnOffDevTypes: dev.updateStateImageOnServer(indigo.kStateImageSel.EnergyMeterOn)

			if "bat"         in data:
				if "value"   in data["bat"] and "batteryLevel" in dev.states: 		self.addToStatesUpdateDict(devID, "batteryLevel", 					data["bat"]["value"])
				if "voltage" in data["bat"] and "batteryVoltage" in dev.states: 	self.addToStatesUpdateDict(devID, "batteryVoltage", 				data["bat"]["voltage"])

			if "charger" in data :
				if "charger" in dev.states: 										self.addToStatesUpdateDict(devID, "charger", 						"USB" if data["charger"] else "Battery"  )

			if "calibrated" in data :
				if "calibrated" in dev.states: 										self.addToStatesUpdateDict(devID, "calibrated", 					"Yes" if data["calibrated"] else "No"  )


			if "mac" in data :
				if "MAC" in dev.states: 											self.addToStatesUpdateDict(devID, "MAC", 								data["mac"])



			if "cloud" in data and "enabled" in data["cloud"]:
				if "cloud" in dev.states:
					if not data["cloud"]["enabled"]: 	info = "disabled"
					else:
						if "connected" in data:
							if  data["cloud"]["connected"]: info = "connected"
							else:							info = "enabled,disconnected"
						else: info = "enabled"
					if True:														self.addToStatesUpdateDict(devID, "cloud", 							info )

			if "update"     in data  and "has_update" in data["update"] and \
									"software_update_available" in dev.states: 		self.addToStatesUpdateDict(devID, "software_update_available", 		"YES" if data["update"]["has_update"]  else "is up to date")

			if "sleep_mode" in data and  "sleepMode" in dev.states:
					mapto = {"m":"minutes", "h":"hours", "s":"seconds", "":"unknown"}
					try: 	yy = mapto[data["sleep_mode"]["unit"]]
					except: yy = "unknown"
					xx = "{:d} {:}".format(data["sleep_mode"]["period"],yy)
					if True:														self.addToStatesUpdateDict(devID, "sleepMode", 						xx, 								xx)

			if "set_volume" in data and "volume" in dev.states: 					self.addToStatesUpdateDict(devID, "volume", 						data["set_volume"])

			if "wifi_sta"   in data and "ipv4_method" in data["wifi_sta"]:
				if "WiFi_ipv4_method" in dev.states: 								self.addToStatesUpdateDict(devID, "WiFi_ipv4_method", 				data["wifi_sta"]["ipv4_method"])


			if "uptime"   in data and "upFor" in dev.states:
				upFor  = int(data["uptime"]/60)
				upForM = upFor%60
				upFor  = int(upFor/60.)
				upForH = upFor%24
				upForD  = int(upFor/24.)
				upFor = ""
				if upForD > 0:
					upFor += "{} Days, ".format(upForD)
					upFor += "{} Hours, ".format(upForH)
				else:
					if upForH > 0: upFor += "{} Hours, ".format(upForH)
				upFor += "{} Minutes".format(upForM)
				#self.indiLOG.log(10, "uptime:{:.0f}  upFor:{} M:{}, H:{}, D:{}".format(data["uptime"]/60, upFor, upForM, upForH, upForD ))
				if True:															self.addToStatesUpdateDict(devID, "upFor", 				upFor, 				upFor)


			if "act_reasons" in data:
				out =""
				for xx in data["act_reasons"]:
					out+=xx+";"

				if len(out) >0:
					if "action_from_device" in dev.states:							self.addToStatesUpdateDict(devID, "action_from_device",				 out.strip(";"))



			if "connect_retries" in data:
				if "WiFi_connect_retries" in dev.states: 							self.addToStatesUpdateDict(devID, "WiFi_connect_retries", 			data["connect_retries"])

			if "wifi_sta"    in data:
				if "rssi" in data["wifi_sta"] and "WiFi_rssi" in dev.states: 		self.addToStatesUpdateDict(devID, "WiFi_rssi", 						data["wifi_sta"]["rssi"], decimalPlaces=0)

				if ("enabled" in data["wifi_sta"] and data["wifi_sta"]["enabled"])  or ("u'connected" in data["wifi_sta"] and data["wifi_sta"]["u'connected"]):
					ipNumber = data["wifi_sta"]["ip"]
					if self.isValidIP(ipNumber):
						if dev.address != ipNumber:
							if self.decideMyLog("SetupDevices"): self.indiLOG.log(30, "ip number changed for devID{}; old:{} new:{}".format(dev.id, dev.address, ipNumber) )
							props = dev.pluginProps
							props["address"] = ipNumber
							dev.replacePluginPropsOnServer(props)
							renew = True

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return renew

####-------------------------------------------------------------------------####
	def fillLight(self, data, dev):
		try:
			if  "lights" not in data: return
			devID = str(dev.id)
			#self.indiLOG.log(10, "fillLight  dev:{}: {}".format(dev.name,data["lights"] ))
			for light in data["lights"]:
				if "overPower" in dev.states and "overpower" in light:
					self.addToStatesUpdateDict(devID, "overPower", light["overpower"])
				mode = "white"
				rgb = 0
				brightness= 0
				white = 0
				red = 0
				blue = 0
				green = 0
				ison = 1
				if "ison" in light :	ison = 1 if  light["ison"] else 0

				if "mode" in dev.states:
					if "mode" in light: mode = light["mode"]
					else:			 	mode = dev.states["mode"]
					self.addToStatesUpdateDict(devID, "mode", mode)
				if mode == "": mode = "white"

				if "red"   in light:
					red		=  min(255,light["red"]    + 0.4)
					red		= 0 if red < 2 else red

				if "green" in light:
					green	=  min(255,light["green"] + 0.4)
					green	= 0 if green < 2 else green

				if "blue"  in light:
					blue	=  min(255,light["blue"]  + 0.4)
					blue	= 0 if blue < 2 else blue

				if "white"  in light:
					white	=  min(255,light["white"] + 0.4)
					white	= 0 if white < 2 else white

				if "brightness"  in light:
					brightness = min(100,light["brightness"]+0.4)

				if  "redLevel"		in dev.states: self.addToStatesUpdateDict(devID, "redLevel",	int(red*100./255.)*ison)
				if  "greenLevel"	in dev.states: self.addToStatesUpdateDict(devID, "greenLevel",	int(green*100./255.)*ison)
				if  "blueLevel"		in dev.states: self.addToStatesUpdateDict(devID, "blueLevel",	int(blue*100./255.)*ison)


				#if self.decideMyLog("Special"): self.indiLOG.log(10, "fillShellyDeviceStates mode:{}, light:{}".format( mode, light) )
				if mode  == "color":
					if "red" in light and "white" in light:
						rgb = (red + green + blue)/3
						if rgb > 2:  # cut off 1 values, need at least 4 to shine
							if "whiteLevel" 	 in dev.states: self.addToStatesUpdateDict(devID, "whiteLevel", 	int(rgb*100./255.)*ison, uiValue="{:d}%".format(int(rgb*100./255.)*ison ))
							if "brightnessLevel" in dev.states: self.addToStatesUpdateDict(devID, "brightnessLevel",int(rgb*100./255.)*ison, uiValue="{:d}%".format(int(rgb*100./255.)*ison ))
						if rgb <=2 and "white" not in light:  # is it off and no white data present?
							if "whiteLevel" 	 in dev.states: self.addToStatesUpdateDict(devID, "whiteLevel", 	0, uiValue="0%")
							if "brightnessLevel" in dev.states: self.addToStatesUpdateDict(devID, "brightnessLevel",0, uiValue="0%")
						elif "white" in light and rgb <= 2:
							if "whiteLevel" 	 in dev.states: self.addToStatesUpdateDict(devID, "whiteLevel", 	int(white*100./255.)*ison, uiValue="{:d}%".format(int(white*100./255.)*ison ))
							if "brightnessLevel" in dev.states: self.addToStatesUpdateDict(devID, "brightnessLevel",int(white*100./255.)*ison, uiValue="{:d}%".format(int(white*100./255.)*ison ))
				elif mode  == "white" and "brightness" in light:
					#if self.decideMyLog("Actions"): self.indiLOG.log(10, "fillShellyDeviceStates setting mode=white, using brigthness, white to {} and bright to :{}".format( int(brightness)*ison, int(brightness)*ison ) )
					if "brightnessLevel" in dev.states: self.addToStatesUpdateDict(devID, "brightnessLevel", int(brightness)*ison, uiValue="{:d}%".format(int(brightness)*ison ))
					if "whiteLevel" 	 in dev.states: self.addToStatesUpdateDict(devID, "whiteLevel",      int(brightness)*ison, uiValue="{:d}%".format(int(brightness)*ison ))
				elif "brightness" in light:
					if "brightnessLevel" in dev.states: self.addToStatesUpdateDict(devID, "brightnessLevel", int(brightness)*ison, uiValue="{:d}%".format(int(brightness)*ison ))

				if "temp" in light and "whiteTemperature" in dev.states:
					#self.indiLOG.log(10, "fillLight   ...  oldwhiteTemperature:{}: filling w {}".format(dev.states["whiteTemperature"], light["temp"] ))
					self.addToStatesUpdateDict(devID, "whiteTemperature", 	light["temp"])


				if "ison"       in light and "onOffState" in dev.states:
					#self.indiLOG.log(40, "checking lights  on dev:{}  light ison:{}".format(dev.name, light["ison"]))
					self.addToStatesUpdateDict(devID, "onOffState",	light["ison"] )
					if light["ison"]:	dev.updateStateImageOnServer(indigo.kStateImageSel.DimmerOn)
					else:				dev.updateStateImageOnServer(indigo.kStateImageSel.DimmerOff)
				if "gain"       in light and "gain"       in dev.states: self.addToStatesUpdateDict(devID, "gain", 		light["gain"])
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return



####-------------------------------------------------------------------------####
	def fillshellydw(self, data, dev):
		try:
			if dev.deviceTypeId.find("shellydw") == -1: return
			devID = str(dev.id)
			if "lux" in data:
				self.addToStatesUpdateDict(devID, "lux", 			data["lux"]["value"], str(data["lux"]["value"])+"[lux]", decimalPlaces=1)
				self.addToStatesUpdateDict(devID, "illumination", 	data["lux"]["illumination"])
			if "accel" in data:
				self.addToStatesUpdateDict(devID, "tilt", 			data["accel"]["tilt"], str(data["accel"]["tilt"])+"º",decimalPlaces=0)
				self.addToStatesUpdateDict(devID, "vibration", 		"no" if data["accel"]["vibration"]==0 else "YES")
			if "sensor" in data:
				self.addToStatesUpdateDict(devID, "state", 			data["sensor"]["state"])
				isOpen = data["sensor"]["state"] != "close"
				self.addToStatesUpdateDict(devID, "onOffState",		isOpen, uiValue="open" if isOpen else "closed", force="ui")

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "{} data:{}".format(dev.id,data))
		return



####-------------------------------------------------------------------------####
	def fillshellyMotion(self, data, dev):
		try:
			if dev.deviceTypeId.find("shellymotionsensor") == -1: return
			devID = str(dev.id)

			if  dev.displayStateImageSel == "SensorOff": forceupdateStateImage = True
			else: 										 forceupdateStateImage = False

			# for status info
			if "lux" in data:
				self.addToStatesUpdateDict(devID, "lux", 			data["lux"]["value"], "{:d} [Lux]".format(data["lux"]["value"]), decimalPlaces=0)
				self.addToStatesUpdateDict(devID, "illumination", 	data["lux"]["illumination"])

			if "sensor" in data:
				motion = data["sensor"]["motion"]
				tamper = data["sensor"]["vibration"] # == tamper
				self.addToStatesUpdateDict(devID, "motionTrigger", 	motion, "no" if motion else "YES")
				self.addToStatesUpdateDict(devID, "tamperTrigger", 	tamper, "no" if tamper else "YES")
				forceupdateStateImage = False

				if tamper:
						self.addToStatesUpdateDict(devID, "onOffState",	True, "Tamper", force = "ui")
						dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensorTripped)
				else:
					if motion:
						self.addToStatesUpdateDict(devID, "onOffState", True, "Motion", force = "ui")
						dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensorTripped)
					else:
						self.addToStatesUpdateDict(devID, "onOffState",	False, "off",   force = "ui")
						dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensor)

			else:
				if forceupdateStateImage:
					dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensor)


			## this is for settings only:
			if "motion" in data:
				if "enabled" in data["motion"]:
					self.addToStatesUpdateDict(devID, "motionTriggerEnabled", 	data["motion"]["enabled"])

				if "blind_time_minutes" in data["motion"]:
					xx = "{:d} minutes".format(data["motion"]["blind_time_minutes"])
					self.addToStatesUpdateDict(devID, "motionBlindTime", 		xx)

				if "sensitivity" in data["motion"]:
					xx = data["motion"]["sensitivity"]
					if  	xx > 168: 	hml = "low"
					elif	xx > 84:  	hml = "med"
					else:				hml = "high"
					xx = "{:d}/256 - {}".format(xx, hml)
					self.addToStatesUpdateDict(devID, "motionThreshold", 		xx)

				if "pulse_count" in data["motion"]:
					xx = "{:d} to trigger".format(data["motion"]["pulse_count"])
					self.addToStatesUpdateDict(devID, "motionPulseCount", 		xx)

				if "operating_mode" in data["motion"]:
					mapto = {"0":"any light", "1":"only when dark", "2":"only when twilight", "3":"only when bright", "":"unknown"}
					try: 	xx = mapto[str(data["motion"]["operating_mode"])]
					except: xx = "unknown"
					self.addToStatesUpdateDict(devID, "motionOperationMode", 	xx)

			if "tamper_sensitivity" in data:
					xx = data["tamper_sensitivity"]
					if   xx  > 84: 	hml = "low"
					elif xx  > 42: 	hml = "med"
					else:			hml = "high"
					xx = "{:d}/127 - {}".format(xx, hml)
					self.addToStatesUpdateDict(devID, "tamperThreshold", 		xx)

			if "twilight_threshold" in data:
					xx = "{:d} [lux]".format(data["twilight_threshold"])
					self.addToStatesUpdateDict(devID, "twilightThreshold", 		xx)

			if "dark_threshold" in data:
					xx = "{:d} [lux]".format(data["dark_threshold"])
					self.addToStatesUpdateDict(devID, "darkThreshold", 			xx)


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "{} data:{}".format(dev.id,data))
		return


####-------------------------------------------------------------------------####
	def fillSHWT(self, data, dev):
		try:
			if dev.deviceTypeId.find("shellyflood")==-1: return
			if "flood" in data  and "Flood" in dev.states:
				#self.indiLOG.log(10, "flood: regular data:{}".format(data) )
				devID = str(dev.id)
				flood = True if data["flood"]  else False
				if flood and not dev.states["onOffState"]:
						#self.indiLOG.log(40, "flood: setting trip to green" )
						self.addToStatesUpdateDict(devID, "Flood", "FLOOD" )
						self.addToStatesUpdateDict(devID, "onOffState",True)
						self.addToStatesUpdateDict(devID, "previousAlarm", dev.states["lastAlarm"])
						self.addToStatesUpdateDict(devID, "lastAlarm", datetime.datetime.now().strftime(_defaultDateStampFormat))
						dev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped)
				if not flood and dev.states["onOffState"]:
						self.addToStatesUpdateDict(devID, "Flood", "dry" )
						self.addToStatesUpdateDict(devID, "onOffState",False)
						dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "{} data:{}".format(dev.id,data))
		return



####-------------------------------------------------------------------------####
	def fillSHSK(self, data, dev):
		try:
			if dev.deviceTypeId != "shellysmoke": return
			if "smoke" in data  and "Smoke" in dev.states:
				#self.indiLOG.log(10, "flood: regular data:{}".format(data) )
				devID = str(dev.id)
				smoke = data["smoke"]
				if smoke and not dev.states["onOffState"]:
						#self.indiLOG.log(40, "flood: setting trip to green" )
						self.addToStatesUpdateDict(devID, "Smoke", "smoke" )
						self.addToStatesUpdateDict(devID, "onOffState",True)
						self.addToStatesUpdateDict(devID, "previousAlarm", dev.states["lastAlarm"])
						self.addToStatesUpdateDict(devID, "lastAlarm", datetime.datetime.now().strftime(_defaultDateStampFormat))
						dev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped)
				if not smoke and dev.states["onOffState"]:
						self.addToStatesUpdateDict(devID, "Smoke", "clear" )
						self.addToStatesUpdateDict(devID, "onOffState",False)
						dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "{} data:{}".format(dev.id,data))
		return


####-------------------------------------------------------------------------####
	def fillSHGAS(self, data, dev):
		try:
			if dev.deviceTypeId != "shellygas":			return
			devID = str(dev.id)

			if "gas_sensor" 		not in data: 		return
			if "concentration" 		not in data:		return
			if "concentration" 		not in data:		return
			if "Gas_concentration" 	not in dev.states: 	return
			if "Alarm" 				not in dev.states: 	return
			if "sensor_state" 		not in dev.states: 	return
			#'data': { u'gas_sensor': {u'sensor_state': u'normal', u'alarm_state': u'none', u'self_test_state': u'completed'}, 'concentration': {u'is_valid': True, u'ppm': 0} }
			#self.indiLOG.log(10, "flood: regular data:{}".format(data) )
			#self.indiLOG.log(40, "flood: setting trip to green" )
			GS = data["gas_sensor"]
			CO = data["concentration"]
			alarmState =  "{}".format(GS["alarm_state"])
			if alarmState == "heavy": alarmState = "high"
			props = dev.pluginProps

			if "self_test_state" not in self.SHELLY[dev.id]: self.SHELLY[dev.id]["self_test_state"] = 0
			if GS["self_test_state"] != "completed":
				#if self.decideMyLog("Special"): self.indiLOG.log(10, "fillSHGAS setting freq to 10 secs" )
				self.SHELLY[dev.id]["pollingFrequency"]	 = 10
			if GS["self_test_state"] == "not_completed" and GS["sensor_state"] == "normal": # startup is finished, but not self test, force selftest
				if "self_test_state" not in self.SHELLY[dev.id] or time.time() - self.SHELLY[dev.id]["self_test_state"] > 100: # only force if last force > 100 secs agao
					self.SHELLY[dev.id]["self_test_state"] = time.time()
					self.addToShellyPollerQueue( dev.id, "self_test", now=True, calledFrom="fillSHGAS")
					warmingUp = "starting"
				else:
					warmingUp = "waiting"
			else:
				warmingUp = "normal"

			if GS["self_test_state"] == "completed" and GS["sensor_state"] == "normal":
				if not dev.states["onOffState"]:
					#if self.decideMyLog("Special"): self.indiLOG.log(10, "fillSHGAS setting freq time" )
					if time.time() - self.SHELLY[dev.id]["self_test_state"] < 50:
						#if self.decideMyLog("Special"): self.indiLOG.log(10, "fillSHGAS setting freq to {}".format(float(dev.pluginProps["pollingFrequency"])) )
						self.SHELLY[dev.id]["pollingFrequency"] = float(props["pollingFrequency"])
					self.addToStatesUpdateDict(devID, "onOffState", True)
			else:
				self.addToStatesUpdateDict(devID, "onOffState", False)


			self.addToStatesUpdateDict(devID, "sensor_state", 	 GS["sensor_state"])
			self.addToStatesUpdateDict(devID, "self_test_state", GS["self_test_state"])


			if CO["is_valid"]:
				if CO["ppm"] > 30: # thats a whiff,
					self.SHELLY[dev.id]["pollingFrequency"] = 15# fast polling if there is any gas
				else:
					self.SHELLY[dev.id]["pollingFrequency"] = float(props["pollingFrequency"])

				self.fillMinMaxSensors(dev,"Gas_concentration",CO["ppm"], decimalPlaces=0)
				self.addToStatesUpdateDict(devID, "Gas_concentration", CO["ppm"], uiValue="{:d} [ppm]".format(CO["ppm"]), decimalPlaces=0)
				self.addToStatesUpdateDict(devID, "sensorValue", CO["ppm"], uiValue="{:d} [ppm]".format(CO["ppm"]), decimalPlaces=0)
			else:
				if GS["sensor_state"] == "warm_up" and warmingUp != "normal":
					self.addToStatesUpdateDict(devID, "Gas_concentration", -99 , uiValue = warmingUp, decimalPlaces=0)
					self.addToStatesUpdateDict(devID, "sensorValue", -99, uiValue=warmingUp)

				elif GS["sensor_state"] == "not_completed" and warmingUp != "normal":
					self.addToStatesUpdateDict(devID, "Gas_concentration", -99 , uiValue = warmingUp, decimalPlaces=0)
					self.addToStatesUpdateDict(devID, "sensorValue", -99, uiValue=warmingUp, decimalPlaces=0)

				elif GS["sensor_state"] == "warmup":
					self.addToStatesUpdateDict(devID, "Gas_concentration", -99 , uiValue = "warmup", decimalPlaces=0)
					self.addToStatesUpdateDict(devID, "sensorValue", -99, uiValue="warmup", decimalPlaces=0)

				else:
					self.addToStatesUpdateDict(devID, "Gas_concentration", -99 , uiValue = "error", decimalPlaces=0)
					self.addToStatesUpdateDict(devID, "sensorValue", -99, uiValue="error", decimalPlaces=0)

			if "useAlarm" in props:
				if props["useAlarm"] != "sensor":
					try:
						alarmLimits = props["useAlarm"] .split("-")
						alarmLimits = [int(alarmLimits[0]),int(alarmLimits[1])]
						if   CO["ppm"] < alarmLimits[0]:	alarmState = "none"
						elif CO["ppm"] > alarmLimits[1]:	alarmState = "high"
						else:								alarmState = "medium"
					except:
						self.indiLOG.log(30,'"Use for Alarm State.." in device edit not set')

			self.addToStatesUpdateDict(devID, "Alarm", alarmState, uiValue=alarmState)

			if   alarmState == _alarmStates[0]: dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn) # green
			elif alarmState == _alarmStates[1]: dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOff)# grey
			elif alarmState == _alarmStates[2]: dev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped) # red
			else: 								dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOff)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "{} data:{}".format(dev.id,data))
		return

####-------------------------------------------------------------------------####
	def fillExternalSensors(self, data, parentDev, children):
		try:
			#   structure: "ext_temperature":{"0":{"tC":22.88,"tF":73.175000},"1":{"tC":23.25,"tF":73.850000}}
			for childDevType in _childDevTypes:
				#self.indiLOG.log(10, "===fillExternalSensors childDevType:{}".format(childDevType))
				if childDevType in data and type(data[childDevType]) == type({}) and data[childDevType] !={}:
					if _childDevTypes[childDevType]["dataKey"] == "": continue # this will select only ext_sensors
					#self.indiLOG.log(10, "===fillExternalSensors childDevType data:{}".format(data[childDevType]))
					for ii in data[childDevType]:
						xxx = data[childDevType][ii]
						devNo 	  = ii
						devNoText = str(int(ii)+1)
						#self.indiLOG.log(10, "===fillExternalSensors ii:{}, xxx:{}".format(ii, xxx))
						if _childDevTypes[childDevType]["dataKey"] in xxx:
							state = _childDevTypes[childDevType]["state"]
							#self.indiLOG.log(10, "===fillExternalSensors state :{},  dev-children:{}".format(state,children))
							if childDevType not in children: continue
							if devNo not in children[childDevType]: continue
							childDevId = children[childDevType][devNo]
							if childDevId ==0: continue
							try: 	childDev = indigo.devices[childDevId]
							except: continue
							#self.indiLOG.log(10, "===fillExternalSensors childDevId :{}".format(childDevId))
							if state in childDev.states:
								#self.indiLOG.log(10, "===fillExternalSensors filling sensor w xxx:{}, key:{}, state:{}".format(xxx, _childDevTypes[childDevType]["dataKey"], state))
								self.fillSensor(childDev, xxx, _childDevTypes[childDevType]["dataKey"], state)
								self.addToStatesUpdateDict(str(childDev.id),"lastMessageFromDevice", datetime.datetime.now().strftime(_defaultDateStampFormat))
								self.SHELLY[childDev.id]["lastMessageFromDevice"] = time.time()
								if "expired" 	 in childDev.states:
									if childDev.states["expired"].find("-") == -1: # do we have a date string, if not just set it o no
											self.addToStatesUpdateDict(childDev.id, "expired", "no" )
									else:  # if datestring, check if we have a no in front
										if childDev.states["expired"].find("no") == -1:
											self.addToStatesUpdateDict(childDev.id, "expired", "no, last expired: {}".format(childDev.states["expired"]) )
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def getChildDevices(self, children):
#        eg: children:{u'shellyswitch25-child': {u'1': 577953272}};
		returnDevs =[]
		devNos =[]
		try:
			for deviceTypeId in children:
				# sort by child number: the stored dict order is not always 1,2,3 (eg em3 phases got mixed up)
				for childDevNo in sorted(children[deviceTypeId], key=lambda x: int(x) if str(x).isdigit() else 999):
					if childDevNo != "":
						devID = children[deviceTypeId][childDevNo]
						childDev = indigo.devices[devID]
						if deviceTypeId in _childDevTypes:
							returnDevs.append(childDev)
							devNos.append(childDevNo)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "deviceTypeId:{}; children {}, devNos:{}".format(deviceTypeId, children, devNos))
		return returnDevs, devNos
####-------------------------------------------------------------------------####
	def getChildDevIDs(self, parentId):
#        eg: children:{u'shellyswitch25-child': {u'1': 577953272}};
		devIDs =[]
		if self.SHELLY[parentId]["children"] == {}: return []
		try:
			for deviceTypeId in self.SHELLY[parentId]["children"]:
				for childDevNo in self.SHELLY[parentId]["children"][deviceTypeId]:
					if childDevNo != "":
						devIDs.append(self.SHELLY[parentId]["children"][deviceTypeId][childDevNo])
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return devIDs

####-------------------------------------------------------------------------####
	def fillInputs(self, data, devs):
		try:
			if "inputs" not in data: return
			devNo = 0
			dts = datetime.datetime.now().strftime(_defaultDateStampFormat)
			for input in data["inputs"]:
				if len(devs) < devNo+1: continue
				try: devIDs = str(devs[devNo].id)
				except:
					self.indiLOG.log(40, "fillInputs, devNo:{}, len(devs):{}, data {} ".format(devNo,len(devs), data))
					continue

				inp = "no"
				useInput = False
				usesInputForOnOff = False
				if "input" in input:
					if   str(input["input"]) == "1": inp = "on"
					else:							 inp = "off"
					if "input" in devs[devNo].states:
						useInput = True
						self.addToStatesUpdateDict(devIDs, "input", inp)
						props = devs[devNo].pluginProps
						if "usesInputForOnOff" in props and props["usesInputForOnOff"]:
							self.addToStatesUpdateDict(devIDs, "onOffState", inp == "on")
							usesInputForOnOff = True

					if "input_"+str(devNo+1) in devs[devNo].states:
						self.addToStatesUpdateDict(devIDs, "input_"+str(devNo+1),	inp)
					#self.indiLOG.log(10, "fillInputs, input: devIDs:{};   inp:{}".format(devIDs, inp) )

				if "lastEvent" in devs[devNo].states: lastEvent = devs[devNo].states["lastEvent"]
				else: lastEvent = ""

				if "event" in input and ( not useInput or (useInput and inp == "on") or usesInputForOnOff ):
					for xxx in [["input_short","S","short"], ["input_short_double","SS","short_double"], ["input_short_tripple","SSS","short_tripple"], ["input_long","L","long"], ["input_long_short","LS","long_short"], ["input_short_long","SL","short_long"]]:
						if input["event"] == xxx[1]  and xxx[0] in devs[devNo].states:
							self.addToStatesUpdateDict(devIDs, xxx[0], dts)
							if "lastEvent" in devs[devNo].states: self.addToStatesUpdateDict(devIDs, "lastEvent",xxx[2]  )
							#self.indiLOG.log(10, "fillInputs,event: devIDs:{};   xxx:{}".format(devIDs, xxx) )
							lastEvent = xxx[1]

				if "event_cnt" in input	and  "event_cnt" in devs[devNo].states:
					uiText = str(input["event_cnt"])
					if lastEvent != "":
						props = devs[devNo].pluginProps
						if "displaySelect" in props:
							if props["displaySelect"] == "event_cnt":
								uiText = "last_Ev#:"+uiText+"-Type:"+lastEvent
					#self.indiLOG.log(10, "fillInputs, event_cnt: devIDs:{};   evc:{}, uiValue:{}".format(devIDs, input["event_cnt"],uiText) )
					self.addToStatesUpdateDict(devIDs, "event_cnt", input["event_cnt"], uiValue=uiText)
				devNo += 1

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return


####-------------------------------------------------------------------------####
	def fillRelays(self,  data, devs):
		try:
			if "relays" not in data: return
			devNo = 0
			for relay in data["relays"]:
				if "ison" in relay:													self.fillSwitch(devs[devNo], relay, "ison")
				if "overPower" in devs[devNo].states and "overpower" in relay:		self.addToStatesUpdateDict(str(devs[devNo].id), "overPower", relay["overpower"])
				devNo += 1


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return


####-------------------------------------------------------------------------####
	def fillRollers(self,  data, devs):
		try:
			if "rollers" not in data: return
			devNo = 0
			for roller in data["rollers"]:
				dev = devs[devNo]
				devId = str(dev.id)
				reverse = dev.pluginProps.get("reverse",False)
				if "positioning" in dev.states and "positioning" in roller:			self.addToStatesUpdateDict(devId, "positioning", roller["positioning"])
				if "calibrating" in dev.states and "calibrating" in roller:			self.addToStatesUpdateDict(devId, "calibrating", roller["calibrating"])
				if "current_pos" in dev.states and "current_pos" in roller:
																					current_pos = int(roller["current_pos"])
																					if reverse: current_pos -= 100
																					self.addToStatesUpdateDict(devId, "current_pos", current_pos)
																					self.addToStatesUpdateDict(devId, "brightnessLevel", current_pos, uiValue="{:d}%".format(current_pos))
				if "last_direction" in dev.states and "last_direction" in roller:	self.addToStatesUpdateDict(devId, "last_direction", roller["last_direction"])
				if "stop_reason"    in dev.states and "stop_reason" in roller:		self.addToStatesUpdateDict(devId, "stop_reason", roller["stop_reason"])
				if "safety_switch"  in dev.states and "safety_switch" in roller:	self.addToStatesUpdateDict(devId, "safety_switch", roller["safety_switch"])
				if "state" 			in dev.states and "state" in roller:
																					self.addToStatesUpdateDict(devId, "state", roller["state"])
																					if   roller["state"] == "open" : self.fillSwitch( dev, {"onOffState":True},  "onOffState")
																					elif roller["state"] == "close": self.fillSwitch( dev, {"onOffState":False}, "onOffState")
				if "power" 	in roller and	"power"	in dev.states:					self.addToStatesUpdateDict(dev.id, "power",  round(roller["power"],self.powerDigits), 	 uiValue="{:.{}f}[W]".format(roller["power"],self.powerDigits), 		decimalPlaces=self.powerDigits)
				devNo += 1

# settings:[{"maxtime":10.00,"maxtime_open":10.00,"maxtime_close":10.00,"default_state":"stop","swap":false,"swap_inputs":false,"input_mode":"openclose","button_type":"toggle","btn_reverse":0,"state":"stop","power":0.00,"is_valid":false,"safety_switch":false,"roller_open_url":"http://192.168.1.50:7987/?roller=open","roller_close_url":"http://192.168.1.50:7987/?roller=close","roller_stop_url":"http://192.168.1.50:7987/?roller=stop","schedule":false,"schedule_rules":[],"obstacle_mode":"disabled","obstacle_action":"stop","obstacle_power":200,"obstacle_delay":1,"safety_mode":"while_opening","safety_action":"stop","safety_allowed_on_trigger":"none","off_power":2,"positioning":true}]
# status [{"state":"stop","power":0.00,"is_valid":false,"safety_switch":false,"overtemperature":false,"stop_reason":"normal","last_direction":"open","current_pos":101,"calibrating":true,"positioning":true}],
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return



####-------------------------------------------------------------------------####
	def fillThermostat(self,  data, devs):
		try:
			#thermostates/0:  --> "thermostats":[{"pos":100.0,"target_t":{"enabled":true,"value":31.0,"units":"C"},"tmp":{"value":21.8,"units":"C","is_valid":true},"schedule":false,"schedule_profile":1,"boost_minutes":0}]
			#status           --> "charger":false,
			if "thermostats" not in data: return
			devNo = 0
			if False and devs[0].name.find(".131") >-1: self.indiLOG.log(20, "fillThermostat Ndevs:{}, data:{}".format(len(devs), data["thermostats"]))
			for therm in data["thermostats"]:
				isOn = False
				if "target_t" in therm:
					if therm["target_t"]["enabled"] and "tmp" in therm:
						if therm["tmp"]["value"] < float(devs[0].states.get("setpointHeat",-1)):
							isOn= True
					elif "pos" in therm:
						if int(therm["pos"]) > 5: 
							isOn= True

			
				for devNo in range(len(devs)):
					if "tmp" 				in therm and	"temperatureInput1"		in devs[devNo].states:	self.fillSensor(devs[devNo], 				therm, "tmp", 			"temperatureInput1")
					if "tmp" 				in therm and	"Temperature"			in devs[devNo].states:	self.fillSensor(devs[devNo], 				therm, "tmp", 			"Temperature")
					if "target_t"			in therm:
						if 									"setpointHeat" 			in devs[devNo].states:	self.fillSensor(devs[devNo], 				therm, "target_t", 		"setpointHeat")
						if 									"hvacHeaterIsOn" 		in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "hvacHeaterIsOn",		isOn)
					if "pos" 				in therm:	
											if 				"valvePosition"			in devs[devNo].states:
																											if therm["pos"] < 0:				self.addToStatesUpdateDict(devs[devNo].id, "valvePosition", 		-1, uiValue="not calibrated") # trv reports pos -1 before calibration
																											else:								self.addToStatesUpdateDict(devs[devNo].id, "valvePosition", 		int(therm["pos"]+0.5), uiValue="{:d}%".format(int(therm["pos"]+0.5)))
																											if therm["pos"] >2.: 				devs[devNo].updateStateImageOnServer(indigo.kStateImageSel.HvacHeating)
																											else:							 	devs[devNo].updateStateImageOnServer(indigo.kStateImageSel.HvacHeatMode)
											if 				"brightnessLevel"			in devs[devNo].states:
																											if therm["pos"] < 0:				self.addToStatesUpdateDict(devs[devNo].id, "brightnessLevel", 		0, uiValue="not calibrated") # dimmer level can not be negative
																											else:								self.addToStatesUpdateDict(devs[devNo].id, "brightnessLevel", 		int(therm["pos"]+0.5), uiValue="{:d}%".format(int(therm["pos"]+0.5)) )
																											if therm["pos"] >2.: 				devs[devNo].updateStateImageOnServer(indigo.kStateImageSel.HvacHeating)
																											else:							 	devs[devNo].updateStateImageOnServer(indigo.kStateImageSel.HvacHeatMode)

					if "schedule" 			in therm and	"schedule" 				in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "schedule", 				"On" if therm["schedule"] else "Off" )
					if "schedule_profile" 	in therm and	"schedule_profile" 		in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "schedule_profile", 		therm["schedule_profile"])
					if "boost_minutes" 		in therm and	"boost_minutes" 		in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "boost_minutes", 		therm["boost_minutes"])
					if "window_open" 		in therm and	"window_open" 			in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "window_open", 			"Yes" if therm["window_open"] else "No")

					if "SupportsHvacOperationMode"		in devs[devNo].states:								self.addToStatesUpdateDict(devs[devNo].id, "SupportsHvacOperationMode", True)
					if "hvacOperationMode"				in devs[devNo].states:								self.addToStatesUpdateDict(devs[devNo].id, "hvacOperationMode", _hvacOpMode["heat"])

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return


####-------------------------------------------------------------------------####
	def fillMeters(self,  data, devs):
		try:
			if "meters" not in data: return
			devNo = 0
			for meter in data["meters"]:
				if devNo > len(devs)-1: continue
				if "power" 	in meter and	"power"				in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "power", 		 round(float(meter["power"]),self.powerDigits), 	 uiValue="{:.{}f}[W]".format(meter["power"],self.powerDigits), 		decimalPlaces=self.powerDigits)
				if "total"	in meter and	"energy" 			in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "energy", 		 round(float(meter["total"]),self.energyDigits), 	 uiValue="{:.{}f}[Wmin]".format(meter["total"],self.energyDigits), 	decimalPlaces=self.energyDigits)
				if "energy" in meter and 	"energy" 			in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "energy", 		 round(float(meter["energy"]),self.energyDigits), 	 uiValue="{:.{}f}[Wmin]".format(meter["energy"],self.energyDigits), 	decimalPlaces=self.energyDigits)
				if "counters" in meter and	"energy_counters" 	in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "energy_counters",str(meter["counters"]).strip("[]"))
				devNo += 1

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return

####-------------------------------------------------------------------------####
	def filleMeters(self,  data, devs):
		try:
			if "emeters" not in data: return
			devNo = 1 	# this is for the child devices, ie shelly EM, start at dev#1
						# need to change indexs  other devices ie EM3 or it might just work .. as soon as I get one
			for emeter in data["emeters"]:
				if devNo > len(devs)-1: break
				##self.indiLOG.log(10, "devNo {} , ndevs(:{};  dev:{}; emeter:{}".format(devNo, len(devs), devs[devNo].name, emeter))
				if "power" 	in emeter and "power" 			in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "power", 		 round(emeter["power"],self.powerDigits), 		uiValue="{:.{}f}[W]".format(emeter["power"],self.powerDigits), 					decimalPlaces=self.powerDigits)
				if "power" 	in emeter and "voltage" 		in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "voltage", 		 round(emeter["voltage"],self.voltageDigits), 	uiValue="{:.{}f}[V]".format(emeter["voltage"],self.voltageDigits), 				decimalPlaces=self.voltageDigits)
				if "power" 	in emeter and "current" 		in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "current", 		 round(emeter["current"],self.currentDigits), 	uiValue="{:.{}f}[A]".format(emeter["current"],self.currentDigits), 				decimalPlaces=self.currentDigits)
				if "pf" 	in emeter and "powerFactor" 	in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "powerFactor", 	 round(emeter["pf"],2), 						uiValue="{:.2f}".format(emeter["pf"]), 												decimalPlaces=2)
				if "reactive" in emeter and "reactive" 		in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "reactive", 		 round(emeter["reactive"],self.energyDigits), 	uiValue="{:.{}f}[Wmin]".format(emeter["reactive"],self.energyDigits), 			decimalPlaces=self.energyDigits)
				if "total" 	in emeter and "energy" 			in devs[devNo].states:	self.addToStatesUpdateDict(devs[devNo].id, "energy", 		 round(emeter["total"],self.energyDigits), 		uiValue="{:.{}f}[Wmin]".format(emeter["total"],self.energyDigits), 				decimalPlaces=self.energyDigits)
				if "total_returned" in emeter and "energyReturned" in devs[devNo].states:
																					self.addToStatesUpdateDict(devs[devNo].id, "energyReturned", round(emeter["total_returned"],self.energyDigits), uiValue="{:.{}f}[Wmin]".format(emeter["total_returned"],self.energyDigits),	decimalPlaces=self.energyDigits)
				if emeter["is_valid"] and emeter["power"] != 0 and "onOffState" in devs[devNo].states:
																					self.addToStatesUpdateDict(devs[devNo].id, "onOffState", True)
																					devs[devNo].updateStateImageOnServer(indigo.kStateImageSel.PowerOn)
				if (not emeter["is_valid"] or emeter["power"] == 0) and "onOffState" in devs[devNo].states:
																					self.addToStatesUpdateDict(devs[devNo].id, "onOffState", False)
																					devs[devNo].updateStateImageOnServer(indigo.kStateImageSel.PowerOff)
				devNo += 1

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return




###-------------------------------------------------------------------------####
	def fillSwitch(self, dev, data, token, onOffState=True, uiValue=""):
		try:
			if onOffState and "onOffState" in dev.states:
				if data[token]:
					self.addToStatesUpdateDict(dev.id, "onOffState",True, uiValue=uiValue, force="ui" if uiValue != "" else "")
					if not dev.states["onOffState"]:
						if "lastOnOffChange" in dev.states and "lastStatusChange" in dev.states:
							self.addToStatesUpdateDict(dev.id, "lastOnOffChange",dev.states["lastStatusChange"])
						self.addToStatesUpdateDict(dev.id, "lastStatusChange",datetime.datetime.now().strftime(_defaultDateStampFormat))
					dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOn)
				else:
					self.addToStatesUpdateDict(dev.id, "onOffState",False, uiValue=uiValue, force="ui" if uiValue != "" else "")
					if dev.states["onOffState"]:
						if "lastOnOffChange" in dev.states and "lastStatusChange" in dev.states:
							self.addToStatesUpdateDict(dev.id, "lastOnOffChange",dev.states["lastStatusChange"])
						self.addToStatesUpdateDict(dev.id, "lastStatusChange",datetime.datetime.now().strftime(_defaultDateStampFormat))
					dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOff)
			else:
					self.addToStatesUpdateDict(dev.id, token, data[token])

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return


####-------------------------------------------------------------------------####
	def fillSensor(self, dev, data, token, state):
		try:
			### we can get:
			### :{u'tF': 72.84, u'tC': 22.69}
			### :{u'value': 72.84,...

			if token not in data: 		return dev
			props = dev.pluginProps
			if dev.id in[0,0]: self.indiLOG.log(10, ":::::fillSensor1  {}, token:{}, state:{}  data:{}".format( dev.name, token,  state,  data ))

			decimalPlaces = ""
			internal = ""
			unit = ""
			if state.split("_internal")[0] in dev.states or state+"_internal" in dev.states or state in dev.states:

				#if dev.id == 1570076651:self.indiLOG.log(10, ":::::fillSensor  passed 1")
				devUnits = self.tempUnits
				try:
					x = float(data[token])
				except:
					try:
						x = float(data[token]["value"])
					except:
						try:
							x = float(data[token]["tC"])
							if state.find("internal") == -1: internal = "_internal"
						except:
							self.indiLOG.log(40, "fillSensor error  token:{}, data:{} ".format(token, data, dev.name ))
							return dev

				if dev.id in [0,0]: self.indiLOG.log(10, "fillSensor2 token:{}, state:{}, x:{}, id:{}".format(token, state, x, dev.id ))
				if state.lower().find("temperature") > -1 or state == "setpointHeat":
					if dev.id in [0,0]: self.indiLOG.log(10, ":::::fillSensor2T  passed ")
					decimalPlaces = self.tempDigits
					try:
						devUnits = self.SHELLY[dev.id]["tempUnits"]
						if token in data:
							if "units" in data[token]:
								devUnits = data[token]["units"]
								if self.SHELLY[dev.id]["tempUnits"] != data["units"]:
									props["tempUnits"] = data[token]["units"]
									dev.replacePluginPropsOnServer(props)
									dev = indigo.devices[dev.id]
									self.SHELLY[dev.id]["tempUnits"] = data["token"]["units"]
					except: pass
					x1 , xui = self.convTemp(x, devUnits)
					#if dev.id == 1715122746: self.indiLOG.log(10, "fillSensor x:{}, x1:{}, xui:{}, devUnits:{}, tempUnits:{}".format(x , x1, xui, devUnits, self.tempUnits ))
					x = x1
					if state == "Temperature_Target" and "Temperature_Target" in dev.states:
						self.addToStatesUpdateDict(str(dev.id), "Temperature_Target", x, uiValue=xui, decimalPlaces=decimalPlaces)

					elif state == "setpointHeat" and "setpointHeat" in dev.states:
						self.addToStatesUpdateDict(str(dev.id), "setpointHeat", x, uiValue=xui, decimalPlaces=decimalPlaces)

					elif state == "temperatureInput1" and "temperatureInput1" in dev.states:
						self.addToStatesUpdateDict(str(dev.id), "temperatureInput1", x, uiValue=xui, decimalPlaces=decimalPlaces)

					elif "Temperature" in dev.states:
						self.addToStatesUpdateDict(str(dev.id), "Temperature", x, uiValue=xui, decimalPlaces=decimalPlaces)
						if "displaySelect" in props and props["displaySelect"] == "Temperature":
							dev.updateStateImageOnServer(indigo.kStateImageSel.TemperatureSensorOn)
						self.fillMinMaxSensors(dev,state,x,decimalPlaces=decimalPlaces)

					elif "Temperature_internal" in dev.states:
						self.addToStatesUpdateDict(str(dev.id), "Temperature_internal", x, uiValue=xui, decimalPlaces=decimalPlaces)
					return dev

				elif state.lower() == "humidity":
					if dev.id in [0,0]: self.indiLOG.log(10, "fillSensor3H token:{},  H:{},  id:{}".format(token, x,  dev.id))
					if state in dev.states:
						x , xui = self.convHum(x)
						self.addToStatesUpdateDict(str(int(dev.id)), state, x, uiValue=xui, decimalPlaces=0)
						if "displaySelect" in props and props["displaySelect"] == "Humidity":
							dev.updateStateImageOnServer(indigo.kStateImageSel.HumiditySensorOn)
						self.fillMinMaxSensors(dev,"Humidity",x,decimalPlaces=0)

				else:
					self.indiLOG.log(10, "fillSensorxx state:{}, not found, token:{}, dev:{}, data:{}".format(state, token, dev.name, data))


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, " token:{}, data:{}".format(token, data ))
		return dev

####-------------------------------------------------------------------------####
	def getTimetimeFromDateString(self, dateString, fmrt=_defaultDateStampFormat):
		if len(dateString) > 9:
			try:
				return  time.mktime(  datetime.datetime.strptime(dateString, fmrt).timetuple()  )
			except:
				return 0
		else:
			return 0



####-------------------------------------------------------------------------####
	def convTemp(self, temp, devUnits):
		try:
			suff=""
			useFormat="{:.1f}"
			temp = float(temp)
			if temp == 999.9:
				return 999.9,"badSensor", 1
			if self.tempUnits == "F":
				suff = "ºF"
				if devUnits == "C":
					temp = temp * 9. / 5. + 32.
			if self.tempUnits == "C":
				suff = "ºC"
				if devUnits == "F":
					temp = (temp -32. ) *5./9.

			if self.tempDigits == 0:
				cString = "%d"
				useFormat ="{:d}"
			else:
				cString = "%.{}f".format(self.tempDigits)
			uiValue = (cString % temp).strip()+suff
			#self.indiLOG.log(10, "convTemp temp:{}, devUnits:{} ui:{}".format(temp, devUnits , uiValue ))
			return round(temp,self.tempDigits) , uiValue
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return -99, ""



####-------------------------------------------------------------------------####
	def convHum(self, hum):
		try:
			return int(float(hum)), "{:.0f}%".format(hum)
		except:
			return -99, ""



####----------------------sensor min / max / average, today and yesterday -----------------------------------####
	def readStatsDefaults(self, prefs):
		# plugin config: daily statistics on / off per type for devices set to "default"
		out = {}
		for key, initial in _statsTypes:
			out[key] = "{}".format(prefs.get("statsDefault_" + key, initial)).lower() in ["true", "1", "yes", "on"]
		return out

	def statsChoice(self, dev, field, typeKey):
		# device edit menu: "default" (plugin config) / "on" / "off"
		# old checkbox values (true / false): the same as the old default of that type = "default", otherwise an explicit on / off
		value = "{}".format(dev.pluginProps.get(field, "default")).lower()
		if value in ["true", "false"]:
			value = "default" if (value == "true") == dict(_statsTypes).get(typeKey, False) else ("on" if value == "true" else "off")
		if value == "on":									return True
		if value in ["off", "0", "no"]:						return False
		return getattr(self, "statsDefault", {}).get(typeKey, dict(_statsTypes).get(typeKey, False))

	def minMaxEnabled(self, dev, key):
		# sum device: checkbox "<kind>_EnableMinMax", default on. other devices: menu default / on / off
		if dev.deviceTypeId == _sumDevType:
			return "{}".format(dev.pluginProps.get(key + "_EnableMinMax", True)).lower() not in ["false", "0", "no"]
		return self.statsChoice(dev, key + "_EnableMinMax", key)

####-------------------------------------------------------------------------####
	def energyDayEnabled(self, dev, key):
		# device edit menu "<state>_EnableToday": default (plugin config) / on / off
		return self.statsChoice(dev, key + "_EnableToday", "energyToday")

	def energyHistoryEnabled(self, dev, key):
		# device edit menu "<state>_EnableHistory": default (plugin config) / on / off
		return self.statsChoice(dev, key + "_EnableHistory", "energyHistory")

	def energy15Enabled(self, dev, key):
		# device edit menu "<state>_Enable15Min": default (plugin config) / on / off
		return self.statsChoice(dev, key + "_Enable15Min", "energy15")

####-------------------------------------------------------------------------####
	def energyDayStats(self, dev, chList, now=None, force=False):
		# energy counters (energy, energyReturned), like homematic: switchpoints <state>At0 = counter value at the start of day / week / month / year (json state, can be edited)
		# <state>Today = counter - At0.day, ThisWeek = counter - At0.week .. at midnight: Today --> Yesterday --> Day_2 .. Day_6, at the change of week / month / year This.. --> Last..
		# counter goes down (reset): each switchpoint := - what was used so far in that period, the totals continue; <state>Reset = date of the reset
		# <state>TodayDate = the day of <state>Today (for restarts)
		try:
			if now is None: now = time.time()
			nowDT		= datetime.datetime.fromtimestamp(now)
			today		= nowDT.strftime("%Y-%m-%d")
			inList		= {c["key"]:c for c in chList}
			devStats	= self.ENERGYDAY.setdefault(dev.id, {})
			dec			= int(getattr(self, "energyDigits", 1))
			def num(state):
				try:	return float(dev.states.get(state, 0) or 0)
				except:	return 0.
			def put(state, value, uiValue=None):
				chList[:] = [cc for cc in chList if cc["key"] != state]
				if uiValue is None:	chList.append({"key":state, "value":value})
				else:				chList.append({"key":state, "value":value, "decimalPlaces":dec, "uiValue":uiValue})
			for key in _energyDayStates:
				if key not in dev.states or (key+"Today" not in dev.states and key+"Last15Min" not in dev.states): continue
				hasHist = key+"ThisWeek" in dev.states and self.energyHistoryEnabled(dev, key)
				hasDay  = key+"Today" in dev.states and key+"At0" in dev.states and (hasHist or self.energyDayEnabled(dev, key))
				has15   = key+"Last15Min" in dev.states and self.energy15Enabled(dev, key)
				if not hasDay and not has15: continue
				if key in inList:	raw, uiRaw = inList[key]["value"], inList[key].get("uiValue", "")
				elif force:			raw, uiRaw = dev.states[key], dev.states.get(key+".ui", "")
				else:				continue
				if isinstance(raw, bool) or raw in ["", None]: continue
				try:	value = float(raw)
				except:	continue
				unit = re.sub(r"^\s*[-+0-9.,]*\s*", "", "{}".format(uiRaw)) # "12.5[Wh]" --> "[Wh]"
				def ui(v): return "{:.{}f}{}".format(v, dec, unit)

				value15 = value
				stats = devStats.get(key)
				if stats is None: # first value after start: continue from the states
					prevDate = "{}".format(dev.states.get(key+"TodayDate", ""))
					try:	last = float(dev.states[key]) if prevDate != "" else value # first time ever: only the reference, nothing counted
					except:	last = value
					at0 = None
					try:
						at0 = json.loads(dev.states.get(key+"At0", "") or "")
						at0 = {per:float(at0[per]) for per in _energyAt0Keys}
					except Exception:
						at0 = None
					if at0 is None: # no or bad switchpoints (older version, edited wrong): from the totals so far
						at0 = {"day":last - num(key+"Today")} if prevDate != "" else {"day":last}
						for per in _energyPeriods: at0[per.lower()] = (last - num(key+"This"+per)) if prevDate != "" and key+"This"+per in dev.states else at0["day"]
						stats = {"at0Changed":True}
					else:
						stats = {"at0Changed":False}
					stats.update({"day":prevDate if prevDate != "" else today, "last":last, "at0":at0, "lastTime":now, "iv":int(now // _energyInterval), "ivSum":0.,
							"days":[num(key+suf) for suf in _energyDaysBack]})
					value15 = None # first value after start: what came in while the plugin was off is not put into one quarter hour
					devStats[key] = stats

				if stats["day"] != today: # new day (also after the plugin was off over midnight)
					self.energyRollDays(key, stats, stats["day"], today, chList, dec, ui, hasDay, hasHist)
					stats["day"] = today

				if now < stats.get("staleUntil", 0) and value >= stats.get("staleAbove", float("inf")): continue # old total after the reset button
				if value < stats["last"]: # counter was reset: the switchpoints go below 0 by what was used so far, the totals continue from the new counter
					for per in stats["at0"]: stats["at0"][per] -= stats["last"]
					stats["at0Changed"] = True
					if hasDay and key+"Reset" in dev.states: put(key+"Reset", nowDT.strftime(_defaultDateStampFormat))
					delta = value
				else:
					delta = value - stats["last"]
				stats["last"] = value
				if has15: self.energyIntervalStats(dev, key, stats, delta if value15 is not None else 0., now, chList, dec, ui)
				if not hasDay: continue
				if stats.get("at0Changed"):
					put(key+"At0", json.dumps({per:round(stats["at0"][per], 3) for per in _energyAt0Keys}))
					stats["at0Changed"] = False
				val = round(value - stats["at0"]["day"], dec)
				if dev.states[key+"Today"] != val or dev.states[key+"TodayDate"] != today:	put(key+"Today", val, ui(val))
				if dev.states[key+"TodayDate"] != today:									put(key+"TodayDate", today)
				if hasHist:
					for per in _energyPeriods:
						val = round(value - stats["at0"][per.lower()], dec)
						if dev.states.get(key+"This"+per) != val: put(key+"This"+per, val, ui(val))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def energyRollDays(self, key, stats, oldDate, today, chList, dec, ui, hasDay, hasHist):
		# a new day: today --> yesterday --> day_2 .. day_6 (also over several days when the plugin was off). switchpoint of the day (and week / month / year if changed) := last counter value
		try:
			dOld = datetime.datetime.strptime(oldDate, "%Y-%m-%d").date()
			dNew = datetime.datetime.strptime(today, "%Y-%m-%d").date()
		except Exception:
			stats["at0"]["day"] = stats["last"]
			stats["at0Changed"] = True
			return
		gap = (dNew - dOld).days
		if gap <= 0: return
		def put(state, v):
			chList[:] = [cc for cc in chList if cc["key"] != state]
			chList.append({"key":state, "value":round(v, dec), "decimalPlaces":dec, "uiValue":ui(v)})
		last = stats["last"]
		back = [last - stats["at0"]["day"]] + stats["days"] # back[i] = used i days before oldDate
		stats["days"] = [back[j - gap] if 0 <= j - gap < len(back) else 0. for j in range(1, len(_energyDaysBack) + 1)]
		for nn, suf in enumerate(_energyDaysBack):
			if (suf == "Yesterday" and hasDay) or (suf != "Yesterday" and hasHist): put(key+suf, stats["days"][nn])
		stats["at0"]["day"] = last
		def periodId(d, per):
			if per == "Week":	return tuple(d.isocalendar()[:2])
			if per == "Month":	return (d.year, d.month)
			return d.year
		def periodStart(d, per):
			if per == "Week":	return d - datetime.timedelta(days=d.weekday())
			if per == "Month":	return d.replace(day=1)
			return d.replace(month=1, day=1)
		for per in _energyPeriods:
			if periodId(dOld, per) == periodId(dNew, per): continue
			if hasHist: put(key+"Last"+per, (last - stats["at0"][per.lower()]) if periodId(dOld, per) == periodId(periodStart(dNew, per) - datetime.timedelta(days=1), per) else 0.)
			stats["at0"][per.lower()] = last
		stats["at0Changed"] = True
		return

####-------------------------------------------------------------------------####
	def energyIntervalPeriodic(self):
		# called every minute: close a finished quarter hour also when no new counter value came (device sends nothing while nothing is used)
		try:
			nowIv = int((time.time() - 90) // _energyInterval) # wait 90 secs after the end of the quarter hour: the last value of the device (sent every minute) still goes into it
			for devId in list(self.ENERGYDAY):
				if not any(stats.get("iv", nowIv) < nowIv for stats in self.ENERGYDAY[devId].values()): continue
				if devId not in indigo.devices or devId in self.ignoredChildren: del self.ENERGYDAY[devId]; continue
				dev = indigo.devices[devId]
				chList = []
				self.energyDayStats(dev, chList, force=True)
				if chList != []: self.execUpdateStatesList(dev, chList)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def energyIntervalStats(self, dev, key, stats, delta, now, chList, dec, ui):
		# energy per quarter hour (:00 :15 :30 :45): the increase since the last value is split by time over the quarter hours it spans
		# a finished quarter hour --> <key>Last15Min (for sql logging / plots, eg electricity cost)
		def close(iv, amount):
			chList[:] = [cc for cc in chList if cc["key"] != key+"Last15Min"] # one entry, the newer quarter hour wins
			chList.append({"key":key+"Last15Min", "value":round(amount, dec), "decimalPlaces":dec, "uiValue":ui(amount)})
		try:
			nowIv = int(now // _energyInterval)
			t0, span = stats["lastTime"], max(0., now - stats["lastTime"])
			if nowIv - stats["iv"] > 4 * 24: # plugin / device was off for more than a day: restart the quarter hours
				stats["iv"], stats["ivSum"], t0, span = nowIv, 0., now, 0.
			rest = delta
			while stats["iv"] < nowIv:
				end  = (stats["iv"] + 1) * _energyInterval
				part = delta * (end - t0) / span if span > 0 and end > t0 else 0.
				part = min(max(part, 0.), rest)
				stats["ivSum"] += part
				rest -= part
				close(stats["iv"], stats["ivSum"])
				stats["iv"] += 1
				stats["ivSum"] = 0.
				t0 = max(t0, end)
			stats["ivSum"] += rest
			stats["lastTime"] = now
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def minMaxTypeStates(self, typeId):
		# states of a device type (from Devices.xml) that can have daily statistics
		try:
			if not hasattr(self, "minMaxTypeKeys"):
				self.minMaxTypeKeys = {}
				root = ElementTree.parse(os.path.join(self.pathToPlugin, "Devices.xml")).getroot()
				for devType in root.iter("Device"):
					states = set(st.get("id") for st in devType.iter("State"))
					self.minMaxTypeKeys[devType.get("id")] = [key for key in _GlobalConst_fillMinMaxStates if key in states]
					self.minMaxTypeKeys[devType.get("id")+"#energy"] = [key for key in _energyDayStates if key in states]
			return self.minMaxTypeKeys.get(typeId, [])
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return []

####-------------------------------------------------------------------------####
	def getDeviceConfigUiXml(self, typeId, devId):
		# device edit: a checkbox "<state>: daily min / max / ave" for each state of the device type that can have statistics (temperature, power, current ..)
		# if not already in Devices.xml. placed before the print props button
		xmlIn = indigo.PluginBase.getDeviceConfigUiXml(self, typeId, devId)
		try:
			# indigo 2026 gives bytes (ElementTree.tostring w encoding UTF-8): work on text, return the same type
			isBytes = isinstance(xmlIn, bytes)
			xml = xmlIn.decode("utf-8") if isBytes else xmlIn
			if not xml or "</ConfigUI>" not in xml or typeId == _sumDevType: return xmlIn
			fields = ""
			def menu(fieldId, label, typeKey):
				if 'id="{}"'.format(fieldId) in xml: return ""
				default = "on" if getattr(self, "statsDefault", {}).get(typeKey, False) else "off"
				return ('<Field id="{}" type="menu" defaultValue="default"><Label>{}:</Label><List>'.format(fieldId, label) +
						'<Option value="default">default (plugin config: {})</Option><Option value="on">on</Option><Option value="off">off</Option></List></Field>'.format(default))
			for key in self.minMaxTypeStates(typeId):
				fields += menu(key + "_EnableMinMax", "{}: daily min / max / ave".format(_minMaxLabels.get(key, key)), key)
			for key in self.minMaxTypeStates(typeId + "#energy"):
				fields += menu(key + "_EnableToday", "{}: used today / yesterday".format(_energyDayStates[key]), "energyToday")
			for key in self.minMaxTypeStates(typeId + "#energy"):
				fields += menu(key + "_EnableHistory", "{}: day-2 .. day-6, week, month, year".format(_energyDayStates[key]), "energyHistory")
			for key in self.minMaxTypeStates(typeId + "#energy"):
				fields += menu(key + "_Enable15Min", "{}: used per 15 min".format(_energyDayStates[key]), "energy15")
			if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "getDeviceConfigUiXml typeId:{}, xml {}, statistics fields added:{}".format(typeId, "bytes" if isBytes else "text", re.findall(r'<Field id="(\w+_Enable\w+)"', fields)))
			if fields == "": return xmlIn
			fields = '<Field id="sepMinMax" type="separator"/><Field id="minMaxLabel" type="label" fontColor="green"><Label>DAILY STATISTICS: min / max (w time) / time weighted average; energy used, today and yesterday</Label></Field>' + fields
			if '<Field id="sepPrintPropsStates"' in xml:	xml = xml.replace('<Field id="sepPrintPropsStates"', fields + '<Field id="sepPrintPropsStates"', 1)
			else:											xml = xml.replace("</ConfigUI>", fields + "</ConfigUI>", 1)
			return xml.encode("utf-8") if isBytes else xml
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return xmlIn

####-------------------------------------------------------------------------####
	def getDeviceStateList(self, dev):
		# the daily statistics states are not in Devices.xml: added here for each sensor state of the device (temperature, humidity, lux ..)
		# that has its checkbox "<state>_EnableMinMax" on (default). called by indigo at device start and after edit / save
		stateList = indigo.PluginBase.getDeviceStateList(self, dev)
		try:
			if stateList is None: return stateList
			if dev.deviceTypeId == _sumDevType: return self.sumDeviceStateList(dev, stateList)
			have = set(st.get("Key", "") for st in stateList)
			for key in _energyDayStates:
				if key not in have: continue
				hist = self.energyHistoryEnabled(dev, key)
				sufs = (_energyDaySuffixes if self.energyDayEnabled(dev, key) or hist else []) + (_energyHistSuffixes if hist else []) + (_energy15Suffixes if self.energy15Enabled(dev, key) else [])
				for suf in sufs:
					sid = key + suf
					if sid in have: continue
					if suf in _energyStringSuffixes:	stateList.append(self.getDeviceStateDictForStringType(sid, sid, sid))
					else:						stateList.append(self.getDeviceStateDictForNumberType(sid, sid, sid))
			for key in _GlobalConst_fillMinMaxStates:
				if key not in have or not self.minMaxEnabled(dev, key): continue
				for suf in _minMaxSuffixes:
					sid = key + suf
					if sid in have: continue
					if key in _minMaxNoMin and suf.startswith("Min"): continue
					if suf.endswith("At"):	stateList.append(self.getDeviceStateDictForStringType(sid, sid, sid))
					else:					stateList.append(self.getDeviceStateDictForNumberType(sid, sid, sid))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return stateList

####-------------------------------------------------------------------------####
	def resetMinMaxSensors(self, init=False):
		# called every hour (and at start): roll over to yesterday after midnight, refresh today's average, also when the sensor did not send anything
		try:
			now = time.time()
			for dev in indigo.devices.iter(self.pluginId):
				if not dev.enabled or dev.deviceTypeId == _sumDevType or dev.id in self.ignoredChildren: continue
				chList = []
				self.minMaxStats(dev, chList, now=now, force=True)
				self.energyDayStats(dev, chList, now=now, force=True)
				if chList != []: self.execUpdateStatesList(dev, chList)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def fillMinMaxSensors(self, dev, stateName, value, decimalPlaces):
		return # done in executeUpdateStatesDict --> minMaxStats for every state in _GlobalConst_fillMinMaxStates

####-------------------------------------------------------------------------####
	def minMaxStats(self, dev, chList, now=None, force=False):
		# for each sensor state (temperature, humidity, lux ..) in chList (or all when force): min, max (w time) and time weighted average for today;
		# after midnight today --> yesterday. appends the stats states that changed to chList
		try:
			if now is None: now = time.time()
			nowDT	= datetime.datetime.fromtimestamp(now)
			today	= nowDT.strftime("%Y-%m-%d")
			nowStr	= nowDT.strftime(_defaultDateStampFormat)
			midnight = time.mktime(datetime.datetime.strptime(today, "%Y-%m-%d").timetuple())
			inList	= {c["key"]:c for c in chList}
			devStats = self.MINMAX.setdefault(dev.id, {})
			for key, dec in _GlobalConst_fillMinMaxStates.items():
				if key not in dev.states or key+"AveToday" not in dev.states or not self.minMaxEnabled(dev, key): continue
				if isinstance(dec, str): dec = int(getattr(self, dec, 1)) # eg powerDigits from plugin config
				if key in inList:	raw, uiRaw = inList[key]["value"], inList[key].get("uiValue", "")
				elif force:			raw, uiRaw = dev.states[key], dev.states.get(key+".ui", "")
				else:				continue
				if isinstance(raw, bool) or raw in ["", None]: continue
				try:	value = float(raw)
				except:	continue
				unit = re.sub(r"^\s*[-+0-9.,]*\s*", "", "{}".format(uiRaw)) # "21.5°C" --> "°C", "17[lux]" --> "[lux]"
				def ui(v): return "{:.{}f}{}{}".format(v, dec, " " if unit[:1].isalpha() else "", unit)

				stats = devStats.get(key)
				if stats is None: # first value after start: continue today's values from the states
					stats = {"day":today, "min":value, "minAt":nowStr, "max":value, "maxAt":nowStr, "integral":0., "seconds":0., "lastValue":value, "lastTime":now}
					try:
						if "{}".format(dev.states[key+"MaxTodayAt"])[:10] == today:
							seconds = max(0., now - midnight)
							stats.update({"max":float(dev.states[key+"MaxToday"]), "maxAt":dev.states[key+"MaxTodayAt"],
										"integral":float(dev.states[key+"AveToday"]) * seconds, "seconds":seconds})
							if key+"MinToday" in dev.states: stats.update({"min":float(dev.states[key+"MinToday"]), "minAt":dev.states[key+"MinTodayAt"]}) # not for power
					except Exception:
						pass
					devStats[key] = stats

				if stats["day"] != today:
					# close the old day at midnight, the last value is valid until then
					dt = max(0., midnight - stats["lastTime"])
					stats["integral"] += stats["lastValue"] * dt
					stats["seconds"]  += dt
					ave = stats["integral"] / stats["seconds"] if stats["seconds"] > 0 else stats["lastValue"]
					for suf, val in [("MinYesterday", stats["min"]), ("MaxYesterday", stats["max"]), ("AveYesterday", ave)]:
						if key+suf in dev.states: chList.append({"key":key+suf, "value":round(val, dec), "decimalPlaces":dec, "uiValue":ui(val)})
					if key+"MinYesterdayAt" in dev.states: chList.append({"key":key+"MinYesterdayAt", "value":stats["minAt"]})
					if key+"MaxYesterdayAt" in dev.states: chList.append({"key":key+"MaxYesterdayAt", "value":stats["maxAt"]})
					midnightStr = today + " 00:00:00"
					stats.update({"day":today, "min":stats["lastValue"], "minAt":midnightStr, "max":stats["lastValue"], "maxAt":midnightStr,
									"integral":0., "seconds":0., "lastTime":midnight})

				dt = max(0., now - stats["lastTime"])
				stats["integral"] += stats["lastValue"] * dt
				stats["seconds"]  += dt
				stats["lastValue"] = value
				stats["lastTime"]  = now
				if value < stats["min"]: stats["min"], stats["minAt"] = value, nowStr
				if value > stats["max"]: stats["max"], stats["maxAt"] = value, nowStr
				ave = stats["integral"] / stats["seconds"] if stats["seconds"] > 0 else value

				for suf, val in [("MinToday", stats["min"]), ("MaxToday", stats["max"]), ("AveToday", ave)]:
					val = round(val, dec)
					if key+suf in dev.states and dev.states[key+suf] != val: chList.append({"key":key+suf, "value":val, "decimalPlaces":dec, "uiValue":ui(val)})
				for suf, val in [("MinTodayAt", stats["minAt"]), ("MaxTodayAt", stats["maxAt"])]:
					if key+suf in dev.states and dev.states[key+suf] != val: chList.append({"key":key+suf, "value":val})
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

#



####------------------shelly poller queue management ----------------------------START
####------------------shelly poller queue management ----------------------------START
####------------------shelly poller queue management ----------------------------START


####-------------------------------------------------------------------------####
	def addToShellyPollerQueue(self, shellyIndigoDevNumber, page, now=False, getStatusDelay=0,calledFrom=""):
		try:
			if self.SHELLY[shellyIndigoDevNumber]["isChild"]: return
			if self.SHELLY[shellyIndigoDevNumber]["state"] != "running":
				self.startShellyDevicePoller("start", shellySelect=shellyIndigoDevNumber)
				time.sleep(0.1)
			try:
				self.SHELLY[shellyIndigoDevNumber]["now"] = now
				if getStatusDelay >0: self.SHELLY[shellyIndigoDevNumber]["getStatusDelay"] = getStatusDelay
				self.SHELLY[shellyIndigoDevNumber]["queue"].put(page)
				if self.decideMyLog("Polling"): self.indiLOG.log(10, "addToShellyPollerQueue ip#:{}; page:{}; now:{};  getStatusDelay:{}".format(self.SHELLY[shellyIndigoDevNumber]["ipNumber"], page, now, time.time()-self.SHELLY[shellyIndigoDevNumber]["getStatusDelay"]))
			except Exception:
				self.indiLOG.log(40, "", exc_info=True)
				self.indiLOG.log(10, "addToShellyPollerQueue error for  devid:{} in shelly:{}".format(shellyIndigoDevNumber,self.SHELLY[shellyIndigoDevNumber]))

			#self.indiLOG.log(10, "addToShellyPollerQueue added devid:{} page:{} to queue:{}".format(shellyIndigoDevNumber, page, list(self.SHELLY[shellyIndigoDevNumber]["queue"].queue)))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			try:
				devName = indigo.devices[int(shellyIndigoDevNumber)].name
			except:
				devName = "does not exist"

			self.indiLOG.log(40, "devid:{} {},  w page called:{} please do print all devices and check for that dev id , called from:{}".format(shellyIndigoDevNumber, devName, page, calledFrom))
		return


####-------------------------------------------------------------------------####
	def startShellyDevicePoller(self, state, shellySelect="all"):
		try:
			if state =="start":
				self.laststartUpdateshellyQueues = time.time()
				for shellyIndigoDevNumber in list(self.SHELLY):
					if self.SHELLY[shellyIndigoDevNumber]["isChild"]: continue
					try:
						if not self.SHELLY[shellyIndigoDevNumber]["deviceEnabled"]:
							continue
					except Exception:
						self.indiLOG.log(40, "shellyIndigoDevNumber:{};  keys:{}".format(shellyIndigoDevNumber, list(self.SHELLY.get(shellyIndigoDevNumber, {}).keys())), exc_info=True)
						continue

					if shellySelect == "all" or shellyIndigoDevNumber == shellySelect:
							if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "starting UpdateshellyQueues for devId:{} ".format(shellyIndigoDevNumber) )
							if self.SHELLY[shellyIndigoDevNumber]["state"] != "running":
								self.startOneShellyDevicePoller(shellyIndigoDevNumber)

			elif state == "restart":
				if (shellySelect == "all" and time.time() - self.laststartUpdateshellyQueues > 70) or shellySelect != "all":
					self.laststartUpdateshellyQueues = time.time()
					for shellyIndigoDevNumber in list(self.SHELLY):
						if self.SHELLY[shellyIndigoDevNumber]["isChild"]: continue
						if not self.SHELLY[shellyIndigoDevNumber]["deviceEnabled"] : continue
						if shellySelect == "all" or shellyIndigoDevNumber == shellySelect:
							if time.time() - self.SHELLY[shellyIndigoDevNumber]["lastCheck"]> 100:
								self.stopShellyDevicePoller(shellySelect=shellyIndigoDevNumber)
								time.sleep(0.5)
							if  time.time() - self.SHELLY[shellyIndigoDevNumber]["lastCheck"]> 100:
								self.startOneShellyDevicePoller(shellyIndigoDevNumber, reason="active messages pending timeout")
							elif self.SHELLY[shellyIndigoDevNumber]["state"] != "running":
								self.indiLOG.log(10, "re - starting UpdateshellyQueues for devId:{} ".format(shellySelect) )
								self.startOneShellyDevicePoller(shellyIndigoDevNumber, reason="not running")
		except Exception:
			self.indiLOG.log(40, "shelly devices:{}".format(list(self.SHELLY.keys())), exc_info=True) # not the full dict: it holds the complete device settings
		return

####-------------------------------------------------------------------------####
	def startOneShellyDevicePoller(self, shellyIndigoDevNumber, reason=""):
		try:
			if self.SHELLY[shellyIndigoDevNumber]["isChild"]: return
			if shellyIndigoDevNumber not in self.SHELLY:
				for dev in indigo.devices.iter(self.pluginId):
					if dev.id == int(shellyIndigoDevNumber):
						self.initShelly(dev.id, dev.states["MAC"], dev.address, deviceTypeId=dev.deviceTypeId, startPoller=False)

			if shellyIndigoDevNumber not in self.SHELLY:
					self.indiLOG.log(10, "no  {} is not in indigo devices, need to create first".format(shellyIndigoDevNumber) )
					return

			if self.SHELLY[shellyIndigoDevNumber]["state"] == "running":
					if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "no need to start Thread, ipnumber {} thread already running".format(self.SHELLY[shellyIndigoDevNumber]["ipNumber"]) )
					return

			if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, ".. (re)starting   thread for ipnumber:{}, state was: {}; reason:{}".format(self.SHELLY[shellyIndigoDevNumber]["ipNumber"], self.SHELLY[shellyIndigoDevNumber]["state"], reason) )
			self.SHELLY[shellyIndigoDevNumber]["lastCheck"]= time.time()
			self.SHELLY[shellyIndigoDevNumber]["state"]	= "start"
			self.SHELLY[shellyIndigoDevNumber]["thread"] = threading.Thread(name=u'self.shellyPollerThread', target=self.shellyPollerThread, args=(shellyIndigoDevNumber,))
			self.SHELLY[shellyIndigoDevNumber]["thread"].start()

			self.SHELLY[shellyIndigoDevNumber]["pushIdActive"]	= "enabled"
			self.SHELLY[shellyIndigoDevNumber]["pushstate"]	= "start"
			self.SHELLY[shellyIndigoDevNumber]["pushthread"] = threading.Thread(name=u'self.pushThreadLoop', target=self.pushThreadLoop, args=(shellyIndigoDevNumber,))
			self.SHELLY[shellyIndigoDevNumber]["pushthread"].start()
			time.sleep(0.2) # give other procs time to finish
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return
###-------------------------------------------------------------------------####
	def stopShellyDevicePoller(self, shellySelect="all"):
		if shellySelect != "all":
			if shellySelect in self.SHELLY:
				if self.SHELLY[shellySelect]["state"] == "running":
					self.indiLOG.log(10, "stopping Thread, ipnumber {}, devId:{}".format(self.SHELLY[shellySelect]["ipNumber"], shellySelect) )
					self.stopOneShellyDevicePoller(shellySelect, reason="")
					return
		else:
			for shellyIndigoDevNumber in list(self.SHELLY):
				self.stopOneShellyDevicePoller(shellyIndigoDevNumber, reason="")
		return
###-------------------------------------------------------------------------####
	def stopOneShellyDevicePoller(self, shellyIndigoDevNumber, reason=""):
		if shellyIndigoDevNumber in self.SHELLY:
			self.SHELLY[shellyIndigoDevNumber]["state"]		= "stop "+reason
			self.SHELLY[shellyIndigoDevNumber]["pushstate"]	= "stop "+reason
			self.SHELLY[shellyIndigoDevNumber]["wsState"]		= "stop "+reason
			self.SHELLY[shellyIndigoDevNumber]["reset"]		= True
		return
####-------------------------------------------------------------------------####
	def resetUpdateQueue(self, shellyIndigoDevNumber):
		self.SHELLY[shellyIndigoDevNumber]["reset"]= True
		return
####-------------------------------------------------------------------------####
	def shellyPollerThread(self, shellyIndigoDevNumber):
		try:
			self.SHELLY[shellyIndigoDevNumber]["state"] = "running"
			threadNumber = time.time()
			if self.decideMyLog("Polling"): self.indiLOG.log(10, "shellyPollerThread starting  for devId:{}; ipnumber# {}, threadNumber:{}".format(shellyIndigoDevNumber, self.SHELLY[shellyIndigoDevNumber]["ipNumber"], threadNumber) )
			tries 		= 0
			retryTime 	= .0
			lastDefaultRequestTime = time.time()
			fromQueue  = True
			lastEXE = time.time()
			ipNumber = self.SHELLY[shellyIndigoDevNumber]["ipNumber"]
			self.SHELLY[shellyIndigoDevNumber]["threadNumber"] = threadNumber
			while self.SHELLY[shellyIndigoDevNumber]["state"] == "running":
				self.SHELLY[shellyIndigoDevNumber]["lastCheck"] = time.time()
				#has another process started? if yes, stop this one.
				if self.SHELLY[shellyIndigoDevNumber]["threadNumber"] != threadNumber:
					if shellyIndigoDevNumber !=0: self.indiLOG.log(10, "shellyPollerThread stopping due to other thread running  for devId:{}; ipnumber# {}".format(shellyIndigoDevNumber, self.SHELLY[shellyIndigoDevNumber]["ipNumber"]) )
					break
				addBack =[]
				ipNumber = self.SHELLY[shellyIndigoDevNumber]["ipNumber"]

				waitStart = time.time()
				for ii in range(1000):
					if time.time() - waitStart > 0.2 + retryTime: break
					time.sleep(0.2 + retryTime)
					try:
						if ipNumber != self.SHELLY[shellyIndigoDevNumber]["ipNumber"]:
							self.indiLOG.log(10, "shellyPollerThread changed IPnumber:{}, continuing w new IP#{};  devId:{}}".format(ipNumber, self.SHELLY[shellyIndigoDevNumber]["ipNumber"], shellyIndigoDevNumber) )
							ipNumber = self.SHELLY[shellyIndigoDevNumber]["ipNumber"]
							break
					except:
						# this device has been removed, exit thread
						if shellyIndigoDevNumber not in self.SHELLY:
							break
					if self.SHELLY[shellyIndigoDevNumber]["now"]:
						lastDefaultRequestTime = -10
						####self.indiLOG.log(10, "shellyPollerThread now: true   ipnumber# {}".format( self.SHELLY[shellyIndigoDevNumber]["ipNumber"]) )
						break


				if shellyIndigoDevNumber not in self.SHELLY: break
				self.SHELLY[shellyIndigoDevNumber]["now"] = False

				if not self.isValidIP(ipNumber):
					retryTime = 1
					continue

				defaultTask 	 = self.SHELLY[shellyIndigoDevNumber]["defaultTask"]
				pollingFrequency = self.SHELLY[shellyIndigoDevNumber]["pollingFrequency"]
				if pollingFrequency == -1:
					pollingFrequency = 10
					if self.SHELLY[shellyIndigoDevNumber]["lastSuccessfullConfigPush"]["finished"] > 0 and time.time() - self.SHELLY[shellyIndigoDevNumber]["lastSuccessfullConfigPush"]["finished"] < self.repeatConfigPush:
						pollingFrequency = _emptyProps[self.SHELLY[shellyIndigoDevNumber]["devTypeId"]]["props"]["automaticPollingFrequency"]
				if self.SHELLY[shellyIndigoDevNumber]["wsConnected"] or self.SHELLY[shellyIndigoDevNumber].get("mqttConnected", False): # device pushes its changes (websocket/mqtt, gen1 mqtt info every 30 secs), polling is just a backup
					pollingFrequency = max(pollingFrequency, 300)
					if self.SHELLY[shellyIndigoDevNumber].get("regularUpdateSeconds", 0) > 0: pollingFrequency = self.SHELLY[shellyIndigoDevNumber]["regularUpdateSeconds"]



				while not self.SHELLY[shellyIndigoDevNumber]["queue"].empty() or (time.time() - lastDefaultRequestTime) > pollingFrequency:
					self.SHELLY[shellyIndigoDevNumber]["lastActive"] = time.time()

					if lastDefaultRequestTime < 0: # this is a now request for status
						lastDefaultRequestTime = 1
						page = defaultTask
						fromQueue = False
						lastDefaultRequestTime = time.time()

					else:
						if not self.SHELLY[shellyIndigoDevNumber]["queue"].empty():
								page = self.SHELLY[shellyIndigoDevNumber]["queue"].get()
								fromQueue = True
						else:
								page = defaultTask
								fromQueue = False
						lastDefaultRequestTime = time.time()

					if page == "status" and time.time() - self.SHELLY[shellyIndigoDevNumber]["getStatusDelay"] < 0:
						lastDefaultRequestTime = max( time.time()-pollingFrequency, self.SHELLY[shellyIndigoDevNumber]["getStatusDelay"]-pollingFrequency )
						continue


					lastEXE = time.time()

					if not self.SHELLY[shellyIndigoDevNumber]["deviceEnabled"]:
						self.SHELLY[shellyIndigoDevNumber]["reset"]= True
						break


					if self.SHELLY[shellyIndigoDevNumber]["ipNumber"] == "":
						continue

					if self.SHELLY[shellyIndigoDevNumber]["reset"]:
						continue

					#if self.decideMyLog("Polling"): self.indiLOG.log(10, " send to ipNumber:{}  page:{}".format(ipNumber, page) )
					usePage = self.mapGen2Page(shellyIndigoDevNumber, page)
					if usePage == _gen2ComponentsPage:	jData , retCode = self.gen2FetchComponents(ipNumber)
					else:								jData , retCode = self.execShellySend(ipNumber, usePage)
					if retCode != "0" and shellyIndigoDevNumber == 0 and page == "settings" and retCode.find("ping") == -1:
						# discovery: gen2 devices have no /settings page, /shelly answers on all generations and has "gen":2 for gen2
						jData2, retCode2 = self.execShellySend(ipNumber, "shelly")
						if retCode2 == "0" and isinstance(jData2, dict) and jData2.get("gen", 1) >= 2:
							if self.decideMyLog("Polling"): self.indiLOG.log(10, "shellyPollerThread discovery ip#:{} is a gen2 device: {}".format(ipNumber, jData2))
							jData, retCode = jData2, retCode2
					#if self.decideMyLog("Polling"): self.indiLOG.log(10, "ret page:{}; json:{}".format(page,jData) )

					if retCode == "0": # all ok?
						self.addtoAnalyzePollerQueue({"shellyIndigoDevNumber":shellyIndigoDevNumber,"page":page,"ipNumber":ipNumber,"data": jData})
						if shellyIndigoDevNumber == 0:
							self.SHELLY[shellyIndigoDevNumber]["ipNumber"] = ""
						tries      = 0
						retryTime  = 0
						continue

					else: # no response, retry ..
						tries      +=1
						retryTime  = 2

						if tries  > 2 and tries <=20: # wait a little longer
							if self.decideMyLog("Polling"): self.indiLOG.log(10, "shellyPollerThread last querry were not successful wait, then try again; ip:{}".format(ipNumber))
							retryTime = tries+4

						if tries  > 20:
							if self.decideMyLog("Polling"): self.indiLOG.log(10, "shellyPollerThread last querry were not successful  skip; ip:{}".format(ipNumber))
							retryTime = 20
							break

						if fromQueue: addBack.append(page)
					if shellyIndigoDevNumber not in self.SHELLY: break

				try: 	self.SHELLY[shellyIndigoDevNumber]["queue"].task_done()
				except: pass
				if addBack !=[]:
					for nxt in addBack:
						self.SHELLY[shellyIndigoDevNumber]["queue"].put(nxt)
				self.SHELLY[shellyIndigoDevNumber]["reset"]=False

		except Exception as e:
			if  "{}".format(e).find("None") == -1:
				self.indiLOG.log(10, exc_info=True)
		try:
			if shellyIndigoDevNumber != 0: self.indiLOG.log(10, "shellyPollerThread: ip#:{}  devId:{}; update thread stopped".format(ipNumber, shellyIndigoDevNumber) )
		except: pass
		return



####-------------------------------------------------------------------------####
	def execShellySend(self,  ipNumber, page, timeoutMax=10):
		ret = ""
		try:
			self.lastUpdateSend = time.time()

			pingR = self.testPing(ipNumber)
			if pingR != 0:
				if self.decideMyLog("Ping") : self.indiLOG.log(10, " ipnumber{}  does not answer ping - , skipping update".format(ipNumber) )
				return  "ping offline", "pingOffline, timeout"

			#if self.decideMyLog("Polling"): self.indiLOG.log(10, "execShellySend  send to ipNumber:{}  page:{}".format(ipNumber, page) )
			retJson,  err = self.getJsonFromDevices(ipNumber, page, timeoutMax=timeoutMax)
			return  retJson, err

		except Exception as e:
			if  "{}".format(e).find("None") == -1:
				self.indiLOG.log(40, "", exc_info=True)
		return  ret, "err"


####-------------------------------------------------------------------------####
	def testPing(self, ipN):
		try:
			ss = time.time()
			ret = subprocess.call("/sbin/ping  -c 1 -W 40 -o " + ipN, shell=True) # send max 2 packets, wait 40 msec   if one gets back stop
			if self.decideMyLog("Ping"): self.indiLOG.log(10, " sbin/ping  -c 1 -W 40 -o {}  ret-code: {}".format(ipN, ret) )

			if int(ret) ==0:  return 0
			self.sleep(0.1)
			ret = subprocess.call("/sbin/ping  -c 1 -W 400 -o " + ipN, shell=True)
			if self.decideMyLog("Ping"): self.indiLOG.log(10, "/sbin/ping  -c 1 -W 400 -o {} ret-code: {}".format(ipN, ret) )

			if int(ret) == 0:  return 0
			return 1
		except Exception as e:
			if  "{}".format(e).find("None") == -1:
				self.indiLOG.log(40, "", exc_info=True)

		return 1




####------------------shelly update queue management ----------------------------END
####------------------shelly update queue management ----------------------------END
####------------------shelly update queue management ----------------------------END





	####-----------------
	########################################
	# General Action callback
	######################
	def actionControlUniversal(self, action, dev):
		###### BEEP ######
		if action.deviceAction == indigo.kUniversalAction.Beep:
			# Beep the hardware module (dev) here:
			# ** IMPLEMENT ME **
			indigo.server.log("sent \"{}\" beep request not implemented".format(dev.name))

		###### STATUS REQUEST ######
		elif action.deviceAction == indigo.kUniversalAction.RequestStatus:
			self.sendStatusRequest(dev)
		return


####-------------------------------------------------------------------------####
	def sendStatusRequest(self, dev):
		try:
			queueID = dev.id
			props = dev.pluginProps
			if int(props["parentIndigoId"]) !=0:	queueID = int(props["parentIndigoId"])

			page = "settings"
			if self.decideMyLog("Actions"): self.indiLOG.log(10, "sending to dev {} page={}".format(dev.name, page))
			time.sleep(0.2)
			self.addToShellyPollerQueue( queueID, page, calledFrom="sendStatusRequest1")
			page = "status"
			if self.decideMyLog("Actions"): self.indiLOG.log(10, "sending to dev {} page={}".format(dev.name, page))
			self.addToShellyPollerQueue( queueID, page, calledFrom="sendStatusRequest2")
			return
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return




	####-----------------
	########################################
	# shell 25 roller calibration, stop go_pos
	######################
####-------------------------------------------------------------------------####
	def rollerMenuCALLBACK(self, valuesDict, typeId=""):
		# one menu item for all roller functions, the actions (Actions.xml) still use the single callbacks below
		try:
			if valuesDict.get("devId", "") in ["", "0"]:
				valuesDict["MSG"] = "select a roller device"
				return valuesDict
			action = valuesDict.get("rollerAction", "")
			if action == "to_pos":
				try:	pos = int(float(valuesDict.get("roller_pos", "")))
				except:	pos = -1
				if not 0 <= pos <= 100:
					valuesDict["MSG"] = "position must be 0..100"
					return valuesDict
				valuesDict["roller_pos"] = str(pos)
				self.startShelly25roller_posCALLBACKmenu(valuesDict)
			elif action == "duration":
				try:	secs = float(valuesDict.get("duration", ""))
				except:	secs = -1
				if secs <= 0:
					valuesDict["MSG"] = "secs must be > 0"
					return valuesDict
				self.startShelly25roller_poswTimerCALLBACKmenu(valuesDict)
			elif action == "stop":		self.startShelly25StopCALLBACKmenu(valuesDict)
			elif action == "calibrate":	self.startShelly25CalibrationCALLBACKmenu(valuesDict)
			else:
				valuesDict["MSG"] = "select an action"
				return valuesDict
			valuesDict["MSG"] = "sent: {}".format(action)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return valuesDict

####-------------------------------------------------------------------------####
	def startShelly25CalibrationCALLBACKaction(self, action1=None, typeId="", devId=0):
		valuesDict = action1.props
		self.startShelly25CalibrationCALLBACKmenu(valuesDict)
		return
####-------------------------------------------------------------------------####
	def startShelly25CalibrationCALLBACKmenu(self, valuesDict, typeId=""):
		page 	= "roller/0/calibrate"
		queueID	= int(valuesDict["devId"])
		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(queueID, page))
		self.addToShellyPollerQueue( queueID, page, now=True, calledFrom="startShelly25CalibrationCALLBACKmenu")
		self.deviceActionList.append({"devId":int(queueID),"action":"checkStatus","notBefore":time.time() + 20})
		return

####-------------------------------------------------------------------------####
	def startShelly25StopCALLBACKaction(self, action1=None, typeId="", devId=0):
		valuesDict = action1.props
		self.startShelly25StopCALLBACKmenu(valuesDict)
		return
####-------------------------------------------------------------------------####
	def startShelly25StopCALLBACKmenu(self, valuesDict, typeId=""):
		page 	= "roller/0/?go=stop"
		queueID	= int(valuesDict["devId"])
		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(queueID, page))
		self.addToShellyPollerQueue( queueID, page, now=True, calledFrom="startShelly25StopCALLBACKmenu")
		self.deviceActionList.append({"devId":int(queueID),"action":"checkStatus","notBefore":time.time() + 20})
		return

####-------------------------------------------------------------------------####
	def startShelly25roller_posCALLBACKaction(self, action1=None, typeId="", devId=0):
		valuesDict = action1.props
		self.startShelly25roller_posCALLBACKmenu(valuesDict)
		return
####-------------------------------------------------------------------------####
	def startShelly25roller_posCALLBACKmenu(self, valuesDict, typeId=""):
		page 	= "roller/0/?go=to_pos&roller_pos="+valuesDict["roller_pos"]
		queueID	= int(valuesDict["devId"])
		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(queueID, page))
		self.addToShellyPollerQueue( queueID, page, now=True, calledFrom="startShelly25roller_posCALLBACKmenu")
		self.deviceActionList.append({"devId":int(queueID),"action":"checkStatus","notBefore":time.time() + 20})
		return

####-------------------------------------------------------------------------####
	def startShelly25roller_poswTimerCALLBACKaction(self, action1=None, typeId="", devId=0):
		valuesDict = action1.props
		self.startShelly25roller_poswTimerCALLBACKmenu(valuesDict)
		return
####-------------------------------------------------------------------------####
	def startShelly25roller_poswTimerCALLBACKmenu(self, valuesDict, typeId=""):
		page 	= "roller/0/?go="+valuesDict["direction"]+"&duration="+valuesDict["duration"]
		queueID	= int(valuesDict["devId"])
		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(queueID, page))
		self.addToShellyPollerQueue( queueID, page, now=True, calledFrom="startShelly25roller_poswTimerCALLBACKmenu")
		self.deviceActionList.append({"devId":int(queueID),"action":"checkStatus","notBefore":time.time() + 20})

		return

####-------------------------------------------------------------------------####
	def gasAlarmSetCALLBACKaction(self, action1=None, typeId="", devId=0):
		valuesDict = action1.props
		self.gasAlarmSetCALLBACKmenu(valuesDict)
		return

####-------------------------------------------------------------------------####
	def gasAlarmSetCALLBACKmenu(self, valuesDict, typeId=""):

		checkStatusTime = time.time() + 20
		if  valuesDict["action"] in ["self_test", "mute", "unmute"]:
			queueID	= int(valuesDict["devId"])
			page = valuesDict["action"]
			if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(queueID, page))
			self.addToShellyPollerQueue( queueID, page, now=True, calledFrom="gasAlarmSetCALLBACKmenu")
			self.deviceActionList.append({"devId":queueID,"action":"checkStatus","notBefore":time.time()+ 20})
			if page.find("test") >-1:
				self.SHELLY[queueID]["self_test_state"] 	= time.time()
				self.SHELLY[queueID]["pollingFrequency"]	= 10

		return


####-------------------------------------------------------------------------####
		#  http://192.168.1.119/thermostats/0/?target_t=20&pos=50&schedule=true&boost_minutes=5&schedule_profile=2
	def thermostatCALLBACKaction(self, action1=None, typeId="", devId=0):
		valuesDict = action1.props
		self.thermostatCALLBACKmenu(valuesDict)
		return

####-------------------------------------------------------------------------####
	def thermostatCALLBACKmenu(self, valuesDict, typeId=""):

		theAction = valuesDict["action"].rstrip("XY")  # "X" / "Y" added at the end of some actions to distinguish visible tags, eg target_tX

		allowedActions = ["target_t","target_t_enabled", "pos", "accelerated_heating", "schedule", "schedule_profile", "schedule_profile", "valve_min_percent", "boost_minutes", "force_close", "calibrate", "reboot", "update", "discoverable", "display_brightness","display_flipped","child_lock"]
		if theAction  in allowedActions:
			queueID	= int(valuesDict["devId"])
		else:
			self.indiLOG.log(30, "thermostatCALLBACKmenu:  action not in allow options {}".format(allowedActions))
			return

		if   theAction in ["accelerated_heating", "force_close", "valve_min_percent"]:			page0 = "/settings/thermostat/0/?"
		elif theAction in ["discoverable","display_brightness","display_flipped","child_lock"]:	page0 = "/settings?"
		elif theAction in ["update"]:	 														page0 = "/ota?"
		elif theAction in ["calibrate", "reboot"]: 												page0 = "/"
		else:																					page0 = "/thermostat/0/?"

		if theAction   == "target_t": 															page = page0+"target_t_enabled=1&target_t={}".format(valuesDict[theAction+"_Value"])
		elif theAction in ["calibrate", "reboot"]:												page = page0+theAction
		elif theAction == "update":																page = page0+"update=1"
		else:																					page = page0+"{}={}".format(theAction, valuesDict[theAction+"_Value"])

		queueID	= int(valuesDict["devId"])
		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(queueID, page))
		self.addToShellyPollerQueue( queueID, page, now=True, calledFrom="thermostatCALLBACKmenu")
		self.deviceActionList.append({"devId":int(queueID),"action":"checkStatus","notBefore":time.time() + 5})

		return

####-------------------------------------------------------------------------####
	def actionControlThermostat(self, action, dev):

		if self.decideMyLog("Actions"): self.indiLOG.log(10, "actionControlThermostat:  {}, type:{}; --  action=\n{}".format(dev.name, dev.deviceTypeId , action))
		theAction = str(action.thermostatAction)
		actionValue = action.actionValue
		actionMode = action.actionMode
		allowedActions = ["IncreaseHeatSetpoint","DecreaseHeatSetpoint"]
		if  theAction not in allowedActions:
			self.indiLOG.log(30, "actionControlThermostat:  action not in allow options {}".format(allowedActions))
			return

		self.indiLOG.log(10, "ACTIONS:  pass 1")

		if theAction in allowedActions:	
			targetT = float(dev.states["setpointHeat"])
			if theAction 	== "IncreaseHeatSetpoint":	targetT += actionValue 
			elif theAction 	== "DecreaseHeatSetpoint":	targetT -= actionValue 
			page = "thermostats/0/?target_t_enabled=1&target_t={:.1f}".format(targetT)

		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending   page:{}".format(dev.id, page))
		self.addToShellyPollerQueue( dev.id, page, now=True, calledFrom="actionControlThermostat")
		self.deviceActionList.append({"devId":dev.id,"action":"checkStatus","notBefore":time.time() + 5})
		return

#


####-------------------------------------------------------------------------####
	def actionControlGeneral(self, action, dev):
		return



	########################################
	# Sensor Action callback
	######################
	def actionControlSensor(self, action, dev):
		return

		###### TURN ON ######
		if action.sensorAction == indigo.kSensorAction.TurnOn:
			self.addToStatesUpdateDict(dev.id,"status", "up")

		###### TURN OFF ######
		elif action.sensorAction == indigo.kSensorAction.TurnOff:
			self.addToStatesUpdateDict(dev.id,"status", "down")

		###### TOGGLE ######
		elif action.sensorAction == indigo.kSensorAction.Toggle:
			if dev.onState:
				self.addToStatesUpdateDict(dev.id,"status", "down")
				dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOff)
			else:
				self.addToStatesUpdateDict(dev.id,"status", "up")
				dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOn)

		self.executeUpdateStatesDict()


# noinspection SpellCheckingInspection
	def actionControlDimmerRelay(self, action, dev):
		try:
			devId = dev.id
			if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS:  {}, type:{}; --  action=\n{}".format(dev.name, dev.deviceTypeId , action))

			props = dev.pluginProps
			if props["isChild"]: queueID = int(props["parentIndigoId"])
			else:				 queueID = dev.id

			if self.isGen2(queueID):
				self.actionControlGen2(action, dev, queueID)
				return


			setAction = False
			actionValues ={}
			IndigoStateMapToShellyDev ={'redLevel':"red", 'greenLevel':"green", 'blueLevel':"blue", 'whiteLevel':"white", "brightnessLevel":"brightness", "whiteTemperature":"temp","TurnOff":"turn","TurnOn":"turn"}
			IndigoStateMapToShellyDev['self_test'] = "self_test"
			IndigoStateMapToShellyDev['mute'] = "mute"
			IndigoStateMapToShellyDev['unmute'] = "unmute"

			page 	  = ""
			extraPage = ""
			checkStatusTime = -1

			try: 	WhiteTemperatureMin = _emptyProps[dev.deviceTypeId]["WhiteTemperatureMin"]
			except:	WhiteTemperatureMin = 1000
			try: 	WhiteTemperatureMax = _emptyProps[dev.deviceTypeId]["WhiteTemperatureMax"]
			except:	WhiteTemperatureMax = 9000
			try:	rgbLimits = _emptyProps[dev.deviceTypeId]["rgbLimits"]
			except:	rgbLimits = [0,0]

			setThermometer = {}


			if dev.deviceTypeId not in ["shellyswitch25-roller", "shellytrv-child"] and ( "redLevel" in dev.states or "brightnessLevel" in dev.states or  "whiteLevel" in dev.states  ):
				if action.deviceAction == indigo.kDeviceAction.SetColorLevels:
					actionValues = action.actionValue
					setAction = True

				setThermometer["lights"] = [{}]

				if dev.deviceTypeId in ["shellydimmer","ShellyVintage","ShellyBulbDuo"]:	channel = "white"
				elif "mode" in dev.states:													channel = dev.states["mode"] # == white or color
				elif "brightnessLevel" in dev.states:										channel = "brightnessLevel"
				else:																		channel = "white"

				if "redLevel" in actionValues: 												channel = "color"
				elif "greenLevel" in actionValues: 											channel = "color"
				elif "blueLevel" in actionValues: 											channel = "color"
				elif "whiteLevel" in actionValues: 											channel = "white"

				setThermometer["lights"][0]["mode"] = channel

				if "onOffState" in dev.states:
					if dev.states["onOffState"]: onOffState = 1
					else: 						 onOffState = -1
				else:							 onOffState = 0


				if self.decideMyLog("Actions"): self.indiLOG.log(10, "Channel: {}".format(channel))

				###### TURN ON ######
				if action.deviceAction == indigo.kDimmerRelayAction.TurnOn:
					actionValues["TurnOn"] 	= "on"
					setAction = True

				###### TURN OFF ######
				if action.deviceAction == indigo.kDimmerRelayAction.TurnOff:
					actionValues["TurnOff"] 	= "off"
					setAction = True

				###### TOGGLE ######
				if action.deviceAction == indigo.kDimmerRelayAction.Toggle:
					if "onOffState" in dev.states:
						if dev.states["onOffState"]: 	actionValues["TurnOff"] = "off"
						else: 							actionValues["TurnOn"] 	= "on"
						setAction = True

					###### SET BRIGHTNESS ######
				if action.deviceAction == indigo.kDimmerRelayAction.SetBrightness:
					if channel == "color":
						actionValues["redLevel"] 	= action.actionValue
						actionValues["greenLevel"] 	= action.actionValue
						actionValues["blueLevel"] 	= action.actionValue
						actionValues["whiteLevel"] 	= 0
					else:
						actionValues["brightnessLevel"] 	= max(0,action.actionValue)
						if "whiteLevel" in actionValues: del actionValues["whiteLevel"]
					setAction = True

					###### set Color level ######
				if action.deviceAction == indigo.kDimmerRelayAction.SetColorLevels:
					if channel == "color":
						actionValues["redLevel"] 	= int(actionValues["redLevel"])
						actionValues["greenLevel"] 	= int(actionValues["greenLevel"])
						actionValues["blueLevel"] 	= int(actionValues["blueLevel"])
						if "whiteLevel" in actionValues: del actionValues["whiteLevel"]
					else:
						if "whiteTemperature" in actionValues:
							actionValues["whiteTemperature"]	= actionValues["whiteTemperature"]
						if "whiteLevel" in actionValues:
							actionValues["brightnessLevel"]	= actionValues["whiteLevel"]
							del actionValues["whiteLevel"]
						try:
							del actionValues["redLevel"]
							del actionValues["greenLevel"]
							del actionValues["blueLevel"]
						except: pass
					setAction = True


					###### BRIGHTEN BY ######
				if action.deviceAction == indigo.kDimmerRelayAction.BrightenBy:
					newBrightness = dev.brightness + action.actionValue
					if newBrightness > 100:
						newBrightness = 100
					if channel == "color":
						actionValues["redLevel"] 	= newBrightness
						actionValues["greenLevel"] 	= newBrightness
						actionValues["blueLevel"] 	= newBrightness
						if "whiteLevel" in actionValues: del actionValues["whiteLevel"]
					else:
						actionValues["brightnessLevel"]	= newBrightness
					setAction = True

					###### DIM BY ######
				if action.deviceAction == indigo.kDimmerRelayAction.DimBy:
					newBrightness = dev.brightness - action.actionValue
					if newBrightness <= 0: 	newBrightness = 1
					if newBrightness >100: 	newBrightness = 100
					if channel == "color":
						actionValues["redLevel"] 	= newBrightness
						actionValues["greenLevel"] 	= newBrightness
						actionValues["blueLevel"] 	= newBrightness
						actionValues["whiteLevel"] 	= 0
					else:
						actionValues["brightnessLevel"]	= newBrightness
					setAction = True

				# for non RGB devices: only use brightness not white level
				if "redLevel" not in dev.states and "whiteLevel" in actionValues:
					del actionValues["whiteLevel"]

				if "channel" in dev.states and channel != dev.states["channel"]:
					extraPage = "settings/?mode={}".format(channel)

				if setAction:
						if self.decideMyLog("Actions"): self.indiLOG.log(10, "Channel: {}, actionValues:{}, IndigoStateMapToShellyDev:{}".format(channel, actionValues, IndigoStateMapToShellyDev))
						ison = False
						for colorAction in IndigoStateMapToShellyDev:
							if colorAction in actionValues:

								#if actionValues[colorAction] == "on": actionValues[colorAction] = 100
								#if actionValues[colorAction] == "off": actionValues[colorAction] = 0

								try: 	actionValues[colorAction] = int(actionValues[colorAction] )
								except: pass

								if colorAction in ["TurnOff","TurnOn"]:
									if self.decideMyLog("Actions"): self.indiLOG.log(10, "colorAction:{}".format(colorAction))
									if "TurnOff" in actionValues and actionValues["TurnOff"] in ["off",0]:
										ison = False
										page += "{}={}&".format("turn", "off")
									if "TurnOn" in actionValues and actionValues["TurnOn"] in ["on",100]:
										ison = True
										page += "{}={}&".format("turn", "on")

								else:
									if actionValues[colorAction] > 0 and not ison and dev.deviceTypeId != "shellytrv":
										ison = True
										page += "{}={}&".format("turn", "on")

								if colorAction == "whiteTemperature": # this requires to be in white channel
									page += "{}={}&".format(IndigoStateMapToShellyDev[colorAction], int(min(int(WhiteTemperatureMax),max(int(WhiteTemperatureMin),int(actionValues[colorAction])))))
									setThermometer["lights"][0]["temp"] = int(min(int(WhiteTemperatureMax),max(int(WhiteTemperatureMin),int(actionValues[colorAction]))))

								elif colorAction == "whiteLevel":
									if actionValues[colorAction] ==0:
										ison = False
										page += "{}={}&".format("turn", "off")
									page += "{}={}&".format(IndigoStateMapToShellyDev[colorAction], int(min(int(rgbLimits[1]),max(int(rgbLimits[0]),int(actionValues[colorAction])*255/100.))))
									setThermometer["lights"][0]["white"] = int(min(int(rgbLimits[1]),max(int(rgbLimits[0]),int(actionValues[colorAction])*255/100.)))

								elif colorAction == "brightnessLevel":
									if actionValues[colorAction] == 0:
										ison = False
										if dev.deviceTypeId != "shellytrv":
											page += "{}={}&".format("turn", "off")
									else:
										ison = True
									page += "{}={}&".format(IndigoStateMapToShellyDev[colorAction], int(min(100,         max(0,int(actionValues[colorAction])))))
									setThermometer["lights"][0]["brightness"] = int(actionValues[colorAction])
									if self.decideMyLog("Actions"): self.indiLOG.log(10, "setting brightnesLevel page: {}, colorAction:{}, actionValues:{}".format(page, colorAction, actionValues[colorAction]))

								else:
									if not( isinstance(actionValues[colorAction], str)):
										page += "{}={}&".format(IndigoStateMapToShellyDev[colorAction], int(min(int(rgbLimits[1]),max(int(rgbLimits[0]),int(actionValues[colorAction])*255/100.))))
										setThermometer["lights"][0][IndigoStateMapToShellyDev[colorAction]] = int(min(int(rgbLimits[1]),max(int(rgbLimits[0]),int(actionValues[colorAction])*255/100.)))


						setThermometer["lights"][0]["ison"] = ison
						setThermometer["lights"][0]["mode"] = channel

				if "mode" in dev.states and channel != dev.states["mode"]:
					extraPage = "settings/?mode={}".format(channel)




			elif dev.deviceTypeId  == "shellyswitch25-roller":
				checkStatusTime = time.time() + 10
				channel = "roller"
				if   action.deviceAction == indigo.kDimmerRelayAction.TurnOn:
					if dev.pluginProps.get("reverse",False): # not implemented yet
						page 	= "go=open"
					else:
						page 	= "go=close"
				elif action.deviceAction == indigo.kDimmerRelayAction.TurnOff:
					if dev.pluginProps.get("reverse",False): # not implemented yet
						page 	= "go=close"
					else:
						page 	= "go=open"

				elif action.deviceAction == indigo.kDimmerRelayAction.Toggle:
					if "state" in dev.states:
						if dev.states["state"] == "close":	page 	= "go=open"
						else:								page 	= "go=close"

				elif action.deviceAction == indigo.kDimmerRelayAction.SetBrightness:
					if dev.pluginProps.get("reverse",False): goPos = 100-int(action.actionValue)
					else:									 goPos = int(action.actionValue)
					page 	= "go=to_pos&roller_pos={}".format(goPos)

			elif dev.deviceTypeId in _relayDevices:
				if self.SHELLY[dev.id]["isChild"]:	channel = "{}".format(dev.states["childNo"])
				else: 								channel	= "0"
				###### TURN ON ######
				if action.deviceAction == indigo.kDimmerRelayAction.TurnOn:
					actionValues["TurnOn"] 	= "on"
					setAction = True

				###### TURN OFF ######
				if action.deviceAction == indigo.kDimmerRelayAction.TurnOff:
					actionValues["TurnOff"] = "off"
					setAction = True

				###### TOGGLE ######
				if action.deviceAction == indigo.kDimmerRelayAction.Toggle:
					if "onOffState" in dev.states:
						if dev.states["onOffState"]: 	actionValues["TurnOff"] = "off"
						else: 							actionValues["TurnOn"] 	= "on"
						setAction = True

				if setAction:
						for thisAction in IndigoStateMapToShellyDev:
							if thisAction in actionValues:
								page += "{}={}&".format("turn", actionValues[thisAction])



			elif dev.deviceTypeId.find("shellygas") !=-1:
				checkStatusTime = time.time() + 20
				page = ""
				if    action.deviceAction == "self_test": 	channel 	= "self_test"
				elif  action.deviceAction == "mute": 		channel 	= "mute"
				elif  action.deviceAction == "unmute": 		channel 	= "unmute"


			elif dev.deviceTypeId == "shellytrv-child":
				if action.deviceAction == indigo.kDimmerRelayAction.SetBrightness: 				newBrightness = action.actionValue
				elif action.deviceAction == indigo.kDimmerRelayAction.DimBy:					newBrightness = dev.brightness - action.actionValue
				elif action.deviceAction == indigo.kDimmerRelayAction.BrightenBy:				newBrightness = dev.brightness + action.actionValue
				elif action.deviceAction == indigo.kDimmerRelayAction.TurnOn:					newBrightness = 100
				elif action.deviceAction == indigo.kDimmerRelayAction.TurnOff:					newBrightness = 0
				else:
					self.indiLOG.log(10, "ACTION not implemented: {}  action:{}".format(dev.name, action) )
					return 
					

				checkStatusTime = time.time() + 20
				channel = "pos"
				page = 	"{}".format(newBrightness)


			else:
				self.indiLOG.log(10, "ACTION not implemented: {}  action:{}".format(dev.name, action) )
				return 

			if len(page) > 0:

				if setThermometer != {}:
					#self.indiLOG.log(10, "setThermometer  send: {}".format(setThermometer ))
					self.fillLight( setThermometer, dev)
					self.executeUpdateStatesDict()

				if extraPage != "":
					self.addToShellyPollerQueue( queueID, extraPage, now=True, getStatusDelay=time.time()+1, calledFrom="actionControlDimmerRelay1")
					time.sleep(0.2)

				page = page.strip("&")
				page = _emptyProps[dev.deviceTypeId]["setPageActionPageOnShellyDev"][channel]+page
				if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: dev {} sending  channel:{};  page:{} deviceTypeId:{}, emptyProps:{}".format(dev.name, channel, page, dev.deviceTypeId, _emptyProps[dev.deviceTypeId]["setPageActionPageOnShellyDev"]))
				now = True if  setThermometer == {} else False
				getStatusDelay = 0 if  setThermometer == {} else time.time()+1
				self.addToShellyPollerQueue( queueID, page, now=True, getStatusDelay=getStatusDelay, calledFrom="actionControlDimmerRelay2")
				if checkStatusTime > 0:
					self.deviceActionList.append({"devId":int(queueID),"action":"checkStatus","notBefore":checkStatusTime})

			else:
				self.indiLOG.log(10, "ACTION not implemented: {}  action:{}".format(dev.name, action ))
				return


			return
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return


####-------------------------------------------------------------------------####
	def pushThreadLoop(self, devId):
		try:
			if self.SHELLY[devId]["pushstate"] == "running": return
			#self.indiLOG.log(10, "pushThreadLoop starting for devId:{}, active:{}".format(devId, devId in self.SHELLY))
			self.SHELLY[devId]["pushstate"] = "running"
			if devId not in self.SHELLY: return

			while self.SHELLY[devId]["pushstate"] == "running":
				if devId not in indigo.devices:
					self.sleep(20)
					if devId not in self.SHELLY: return
					continue
				self.sleep(2)
				#if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "pushThreadLoop looping for devId:{}, pushstate:{}, active:{}, lastfinish:{}".format(devId, self.SHELLY[devId]["pushstate"], self.SHELLY[devId]["pushIdActive"], time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"]))

				if self.SHELLY[devId]["pushIdActive"] == "new":
					self.SHELLY[devId]["pushIdActive"] = "active"
					if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "pushThreadLoop adding devId: {} to execPush".format(devId))
					self.execPush(devId, delay = 0)
					self.SHELLY[devId]["pushIdActive"] = "waiting"

				if self.SHELLY[devId]["pushIdActive"] == "stop":
					self.SHELLY[devId]["pushIdActive"] = "waiting"
					self.sleep(5)

				if devId not in self.SHELLY: return

			if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "pushThreadLoop stopped ")
		except Exception as e:
			if  "{}".format(e).find("None") == -1:
				self.indiLOG.log(40, "", exc_info=True)
		return


####-------------------------------------------------------------------------####
	def addToPushConfigToShellyDeviceQueue(self, devId, delay = 0):
		try:
			if devId not in self.SHELLY: 	return
			dev = indigo.devices[int(devId)]
			if not dev.enabled: 			return
			if self.SHELLY[devId]["pushIdActive"] in ["active","stop"]:
				if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "addToPushConfigToShellyDeviceQueue devId:{} not adding, already in queue".format(devId))
				return
			if time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] < 200:
				if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "addToPushConfigToShellyDeviceQueue devId:{} not adding, just finished {:.0f} secs ago".format(devId,time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"]))
				return
			if time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["started"] < 3600: # redo only after 1 hour
				if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "addToPushConfigToShellyDeviceQueue devId:{} not adding, started {:.0f} secs ago".format(devId,time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"]))
				return
			if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "addToPushConfigToShellyDeviceQueue adding dev:{}, lastfinish:{}".format(dev.name, time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] ) )
			self.SHELLY[devId]["pushIdActive"] = "new"

		except Exception as e:
			if  "{}".format(e).find("None") == -1:
				self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def execPush(self, devId, delay = 0):
		try:
			if devId not in self.SHELLY: return
			self.sleep(delay)
			dev = indigo.devices[int(devId)]
			if not dev.enabled: return
			deviceTypeId 		= dev.deviceTypeId
			props 				= dev.pluginProps
			ipNumber 			= self.SHELLY[devId]["ipNumber"]
			port 				= self.portOfShellyDevices
			pushTried 			= False
			pushSuccessfull 	= False
			delayCounter 		= 0
			delayEveryx 		= 3
			SleepFor 			= 10
			sleepAfterTimeout 	= 63.
			retCode 			= "0"
			self.addToShellyPollerQueue(devId, "settings", calledFrom="execPush")
			self.sleep(1)
			if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "addToPushConfigToShellyDeviceQueue starting for :{}, last pushes:{} ".format(dev.name, self.SHELLY[devId]["lastSuccessfullConfigPush"]) )

			# if sucess full push in the last 5 minutes do not try again
			if self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"]  > 0 and time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"]  < 300: return
			# do not try longer than 5 minutes to push config
			if self.SHELLY[devId]["lastSuccessfullConfigPush"]["started"]   > 0 and time.time() - self.SHELLY[devId]["lastSuccessfullConfigPush"]["started"]   > 300:
				return

			# set starting time stamp for above test
			if self.SHELLY[devId]["lastSuccessfullConfigPush"]["started"] < 0:
				self.SHELLY[devId]["lastSuccessfullConfigPush"]["started"] = time.time()

			retCode = "0"
			for prop in props:
				#self.indiLOG.log(10, "checking for push props devId:{} , prop:{}, props[prop]:{}".format(devId, prop, props[prop]) )
				if prop.find("SENDTOSHELLYDEVICE-") > -1:
					if props[prop] == "none": break
					if prop not in _settingCmds:
						self.indiLOG.log(30, "props devId:{} , prop:{} not defined, check code".format(devId, prop) )
						break
					if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "SENDTOSHELLYDEVICE: {} -> {}".format(props, props[prop] ) )

					for tries in range(2):
						if self.SHELLY[devId]["pushIdActive"] == "stop": 	
							self.indiLOG.log(10, "stopping push for devId:{}  pushIdActive==stop".format(devId, prop, props[prop]) )
							return
						if self.SHELLY[devId]["pushstate"] != "running":	
							self.indiLOG.log(10, "stopping push for devId:{}  state !=running".format(devId) )
							return


						## remove tag then
						##  replace -.- with / and QqQ with ?  ..  /? do not work in XML tag name
						## should be come something like:  settings/relay/1?btn_type=toggle

						cmd 			= _settingCmds[prop][0]
						setTo 			= props[prop]
						findItem 		= _settingCmds[prop][1]
						page 			= cmd + setTo
						if page not in self.SHELLY[devId]["lastSuccessfullConfigPush"]:
							self.SHELLY[devId]["lastSuccessfullConfigPush"][page]  = -10


						delayCounter += 1
						if retCode != "0" and retCode.find("timeout") >-1:
							if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "delaying send by {} due to retcode {}".format(sleepAfterTimeout, retCode[0:50]) )
							for ii in range(int(sleepAfterTimeout)):
								self.indiLOG.log(20, "page:{}; tesL in Shelly:{};  loopc:{}".format(page, self.SHELLY[devId]["lastSuccessfullConfigPush"], ii ))
								if self.testPing(ipNumber) == 0: break
								self.sleep(0.5)
						elif delayCounter %delayEveryx == 0:
							if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "delaying send by {} secs after {} sends".format(SleepFor, delayCounter) )
							self.sleep(SleepFor +delayCounter/5)
						else:
							self.sleep(1.5)

						if page not in self.SHELLY[devId]["lastSuccessfullConfigPush"]:
							self.SHELLY[devId]["lastSuccessfullConfigPush"][page]  = -10

						if self.SHELLY[devId]["lastSuccessfullConfigPush"][page]  < 200:
							if self.decideMyLog("SetupDevices"):self.indiLOG.log(10, "{},  setting page >{}<".format(ipNumber, page) )
							pushTried = True
							jData, retCode = self.execShellySend(ipNumber, page, timeoutMax=2)
							udata =  "{}".format(jData)
							if udata.find( findItem ) == -1:
								if udata.find("offline")  == -1:
									self.indiLOG.log(10, "send config to devId:{} not successfull for http://{}/{}, answer not ok:>{}<".format(devId, ipNumber, page, udata) )
								continue
							else:
								self.SHELLY[devId]["lastSuccessfullConfigPush"][page] = time.time()
								self.indiLOG.log(10, "send config params to devId:{},  answer ok  http://{}/{}<".format(devId, ipNumber, page) )
								break


			if "action_url" in _emptyProps[deviceTypeId] and self.sensorApiVersion in _emptyProps[deviceTypeId]["action_url"]:
					pageBack = "http://"+self.IndigoServerIPNumber+":"+str(self.portOfIndigoServer)
					actionURLs = _emptyProps[deviceTypeId]["action_url"][self.sensorApiVersion]
					urlPrefix  = _emptyProps[deviceTypeId].get("action_urlPrefix", _urlPrefix)[self.sensorApiVersion] # trv only takes urls[0][url]=

					existingActionSettings, retCode = self.execShellySend(ipNumber, _statusActionPage[self.sensorApiVersion], timeoutMax=10)
					currentActions = "" #  "{}".format(currentActions)
					if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "action actionURLs :{}\n exitings Actions:{}".format(actionURLs, existingActionSettings) )

					for parameter in actionURLs: # eg parameter = settings/actions?report_url="
						for setting in actionURLs[parameter]:
							searchFor1 = actionURLs[parameter][setting]
							searchFor2 = pageBack

							## define page to be send to shelly device
							# eg settings = "none"  ;actionURLs[parameter][setting] = "data?"
							if setting == "none":
								if searchFor1 in currentActions and searchFor2 in currentActions:
									pushSuccessfull = True
									if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "action already set: {};  >{}< >{}< ".format(dev.name, searchFor1, searchFor2) )
									break
								page = parameter+urlPrefix+"="+pageBack +"/?"+ actionURLs[parameter][setting]
								###  = eg settings/?report_url=ttp://ip:port/data?"
							elif actionURLs[parameter][setting] == "disable":
								searchFor1 = parameter
								searchFor2 = "x"
								if searchFor1 in currentActions and searchFor2 in currentActions:
									if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "action already set: {};  >{}< >{}< ".format(dev.name, searchFor1, searchFor2) )
									pushSuccessfull = True
									break
								page = parameter +urlPrefix+"="+ setting + "=x"
								###  = eg settings/relay/0?shortpush_url="
							else:
								if searchFor1 in currentActions and searchFor2 in currentActions:
									if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "action already set: {};  >{}< >{}< ".format(dev.name, searchFor1, searchFor2) )
									self.SHELLY[devId]["lastSuccessfullConfigPush"][currentActions] = time.time()
									break
								page = parameter + setting + urlPrefix+ "=" + pageBack +"/?"+ actionURLs[parameter][setting]
								###  = eg settings/relay/0?btn_on_url=http://ip:port/input=on"

							# allready done?
							if page not in self.SHELLY[devId]["lastSuccessfullConfigPush"]:
								self.SHELLY[devId]["lastSuccessfullConfigPush"][page] = -10
							if self.SHELLY[devId]["lastSuccessfullConfigPush"][page] > 200: continue

							# if not try twice
							for tries in range(2):
								if self.SHELLY[devId]["pushIdActive"] == "stop": 	return
								if self.SHELLY[devId]["pushstate"]    != "running": return
								delayCounter += 1
								if retCode != "0" and retCode.find("timeout") > -1:
									if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "delaying send by {} due to retcode {}".format(sleepAfterTimeout, retCode[0:50]) )
									for ii in range(int(sleepAfterTimeout)):
										if self.testPing(ipNumber) == 0: break
										self.sleep(0.5)
								elif delayCounter%delayEveryx == 0:
									if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "delaying send by {} secs after {} sends".format(SleepFor, delayCounter) )
									self.sleep(SleepFor+delayCounter/5.)
								else:
									self.sleep(1.5)

								if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "action setting tries:{}; :{}< parm[]:{}< ".format(tries, setting,actionURLs[parameter][setting]) )
								searchFor1 =  "{}".format(actionURLs[parameter][setting])
								searchFor2 =  "{}".format(pageBack)



								if self.decideMyLog("SetupDevices"): self.indiLOG.log(10, "{}, sending action page:{}".format(ipNumber, page) )
								pushTried = True
								jData, retCode = self.execShellySend(ipNumber, page, timeoutMax=2)
								udata =  "{}".format(jData)
								s1 = udata.find(searchFor1) >-1
								s2 = udata.find(searchFor2) >-1
								if  not s1 or not s2: # not successfull
									if udata.find("offline") == -1:
										self.indiLOG.log(10, "send action_url to devId:{},  search1:>>{}<< ok?:{}, search2:>>{}<< ok?:{}\nanswer not ok:>{}<".format(devId, searchFor1, s1, searchFor2, s2, udata) )
									continue
								else:
									self.indiLOG.log(10, "send action_url to devId:{},  answer ok  http://{}/{}".format(devId, ipNumber, page) )
									self.SHELLY[devId]["lastSuccessfullConfigPush"][page] = time.time()
									break

			if self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] == -10:
				out = ""
				for xx in self.SHELLY[devId]["lastSuccessfullConfigPush"]:
					if xx in ["started","finished"]: continue
					if self.SHELLY[devId]["lastSuccessfullConfigPush"][xx] != -10: continue
					out += xx+"; "
				if out !="":
					self.indiLOG.log(30, "config push to {} not (yet) accepted by device, check plugin config \"Shelly devices api version\" (current fw needs 2021); not set: {}".format(dev.name, out) )
				else:
					self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] = time.time()

			if self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] != -10:
				self.SHELLY[devId]["lastSuccessfullConfigPush"]["finished"] = time.time()
				self.indiLOG.log(20, "successfull parameter push to devId:{}, details in ....Logs/com.karlwachs.shellyDirect/plugin.log file ".format(dev.name) )
				self.pushRequest = -1

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return




##############################################################################################

	####-----------------	 ---------
	def getJsonFromDevices(self, ipNumber, page, jsonAction="", port = "", testHTTP=False, noJson=False, timeoutMax=10 ):

		try:
			if self.decideMyLog("Special"): self.indiLOG.log(10, "getJsonFromDevices: ip:{} page:{}".format(ipNumber, page) )
			if not self.isValidIP(ipNumber): return {}, "ipNotValid"

			usePort = str(self.portOfShellyDevices)
			method  = self.useCurlOrPymethod
			# python requests (urllib3) always encodes [ ] in the url, gen1 firmware then ignores the parameter (urls[0][url]=, urls[]=): use curl for these pages
			if method == "requests" and page.find("[") > -1 and page.find("rpc/") != 0: method = "/usr/bin/curl"
			if port !="": usePort = str(port)
			if method.find("curl") > -1:
				if len(self.userIDOfShellyDevices) >0:
					UID = " -u "+self.userIDOfShellyDevices+":"+self.passwordOfShellyDevices
				else: UID = ""
				#usepage = page.replace("[","\[").replace("]","\]")
				usepage = page
				gen2Auth = ""
				if page.find("rpc/") == 0 and len(self.passwordOfShellyDevices) >0: # gen2 devices: digest auth, user is always admin
					gen2Auth = " --digest -u 'admin:"+self.passwordOfShellyDevices+"'"
				cmdR  = method+" -m "+str(timeoutMax)+gen2Auth+" --globoff 'http://"+ipNumber+":"+usePort+"/"+usepage+"'"

				if self.decideMyLog("Polling"): self.indiLOG.log(10, "Connection: "+cmdR )
				try:
					ret, err = self.readPopen(cmdR)
					if testHTTP: return {}, "0"
					if noJson: return {}, "0"
					try:
						jj = json.loads(ret)
					except :
						retCode = "timeout" if err.find("timed out") >-1 else err[0:50]
						if ipNumber != self.HTTPlisternerTestIP:
							self.indiLOG.log(10, "Shelly curl response from {}  no json object returned: >{}<>{}<".format(ipNumber, ret, retCode) )
						return {}, retCode
					if  jsonAction == "print":
						self.indiLOG.log(10, " Connection  info\n{}".format( json.dumps(jj, sort_keys=True, indent=2)) )

					return jj, "0"

				except	Exception:
					self.indiLOG.log(40, "", exc_info=True)
				return {}, "1"

			############# does not work on OSX	el capitan ssl lib too old	##########
			elif method == "requests":

				url = "http://"+ipNumber+":"+usePort+"/"+page

				request = requests.Session()
				try:
						if page.find("rpc/") == 0 and len(self.passwordOfShellyDevices) >0:
							resp = request.get(url, auth=requests.auth.HTTPDigestAuth("admin", self.passwordOfShellyDevices), timeout=timeoutMax)
						elif len(self.userIDOfShellyDevices) >0:
							resp = request.get(url, auth=(self.userIDOfShellyDevices, self.passwordOfShellyDevices), timeout=timeoutMax)
						else:
							resp = request.get(url, timeout=timeoutMax)
						if testHTTP: return {}, "0"

						try:
							jj = resp.json()
						except :
							if noJson: return {}, "0"
							r = "{}".format(resp)
							r =  "timeout" if r.find("timed out")>-1 else r[0:50]
							# gen2+ devices have no /settings page (404): expected during discovery, the caller then asks /shelly
							if page == "settings" and getattr(resp, "status_code", 0) == 404:
								if self.decideMyLog("Polling"): self.indiLOG.log(10, "Shelly {} has no /settings page (gen2+ device), trying /shelly".format(ipNumber))
							else:
								self.indiLOG.log(40, "Shelly reponse from {} url:{},  no json object returned:>{}<".format(ipNumber, url, resp) )
							return {}, r

						if  jsonAction == "print":
							self.indiLOG.log(10, " Connection  info\n{}".format(json.dumps(jj, sort_keys=True, indent=2)) )

						return jj, "0"

				except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
					# same as curl: device not reachable is not an error, the caller retries
					if testHTTP: return {}, "0"
					if self.decideMyLog("Polling"): self.indiLOG.log(10, "Shelly requests to {} url:{} failed: {}".format(ipNumber, url, "{}".format(e)[:100]))
					return {}, "timeout"
				except	Exception:
					if testHTTP: return {}, "0"
					self.indiLOG.log(40, "url testHTTP:{}, used: {}".format(testHTTP, url), exc_info=True)
				finally:
					request.close()

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return {}, "1"



####-------------------------------------------------------------------------####


	def addToStatesUpdateDict(self,devId,key,value,uiValue="",decimalPlaces="", force=""):
		devId= "{}".format(devId)
		#self.indiLOG.log(10, "addToStatesUpdateDict devId:{}; key:{}, value:{}; uiValue:{}, decPlace:{}".format(devId,key,value,uiValue,decimalPlaces) )
		try:
				if devId not in self.updateStatesDict:
					self.updateStatesDict[devId] = {}
				if key in self.updateStatesDict[devId]:
					if value == self.updateStatesDict[devId][key]["value"]: return
				self.updateStatesDict[devId][key] = {"value":value,"decimalPlaces":decimalPlaces,"uiValue":uiValue, "force":force}

			#self.updateStatesDict = local
		except Exception as e:
			if	 "{}".format(e).find("UnexpectedNullErrorxxxx") >-1: return
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def executeUpdateStatesDict(self,onlyDevID="0",calledFrom=""):
		try:
			if len(self.updateStatesDict) ==0: return
			#self.indiLOG.log(10, "executeUpdateStatesList  updateStatesList: {}".format(self.updateStatesDict))
			onlyDevID =  "{}".format(onlyDevID)

			local ={}
			#
			if onlyDevID == "0":
				for ii in range(5):
					try:
						local = copy.deepcopy(self.updateStatesDict)
						break
					except Exception as e:
						self.sleep(0.05)
				self.updateStatesDict={}

			elif onlyDevID in self.updateStatesDict:
				for ii in range(5):
					try:
						local = {onlyDevID: copy.deepcopy(self.updateStatesDict[onlyDevID])}
						break
					except Exception:
						self.sleep(0.05)

				try:
					del self.updateStatesDict[onlyDevID]
				except Exception:
					pass
			else:
				return

			self.lastexecuteUpdateStatesDictCalledFrom = (calledFrom,onlyDevID)

			dateString = datetime.datetime.now().strftime(_defaultDateStampFormat)
			for devId in local:
				#self.indiLOG.log(10, "dev:{}   updating {}".format(devId, local))
				if onlyDevID !="0" and onlyDevID != devId: continue
				if devId == "0": continue
				try: devID = int(devId)
				except Exception:
					self.indiLOG.log(40, "executeUpdateStatesDict bad devID:{}, local:{}".format(devId, local[devId] ))

					continue
				oneNew = False
				onOffStateNotChanged = True
				if len(local[devId]) > 0:
					changedOnly = []
					dev = indigo.devices[devID]
					props = dev.pluginProps
					if devID in self.ignoredChildren: continue # child switched off in the parent device edit
					for state in local[devId]:
						if state not in dev.states:
							self.indiLOG.log(40, "executeUpdateStatesDict dev:{} state:{} not present ".format(dev.name, state) )
							continue
						# the sql logger sets the column type from the first value, so the value type must always match Devices.xml
						local[devId][state]["value"] = self.matchStateValueType(dev.deviceTypeId, state, local[devId][state]["value"])

						if state == "onOffState" and dev.states["onOffState"] != local[devId][state]["value"]:
							onOffStateNotChanged = False
							oneNew = True

						#if devID == 1883741046 : self.indiLOG.log(10, "executeUpdateStatesDict dev:{} state:{} values:{} new:{} ".format(dev.name, state, dev.states[state] , local[devId][state]["value"]) )

						if local[devId][state]["force"] == "":
							if dev.states[state] == local[devId][state]["value"]: continue
						elif local[devId][state]["force"] == "ui":
							if state+".ui" in dev.states:
								if dev.states[state+".ui"] == local[devId][state]["uiValue"]: continue

						if state in _analogChangeMin and self.analogChangePercent > 0:
							if time.time() - self.stateLastWrite.get((devID, state), 0) < _analogRefreshSeconds and self.analogChangeIsSmall(state, local[devId][state]["value"], dev.states[state]): continue
							self.stateLastWrite[(devID, state)] = time.time()
						elif state in _stateMinWriteSeconds:
							if time.time() - self.stateLastWrite.get((devID, state), 0) < _stateMinWriteSeconds[state]: continue
							self.stateLastWrite[(devID, state)] = time.time()

						dd = {"key":state, "value":local[devId][state]["value"]}
						if local[devId][state]["uiValue"]		!="": dd["uiValue"]			= local[devId][state]["uiValue"]
						if local[devId][state]["decimalPlaces"]	!="": dd["decimalPlaces"]	= local[devId][state]["decimalPlaces"]


						if state.find("last") == -1 and state.find("previous") == -1 and state.find("upFor") == -1:
							if self.logStateChanges == "all" or (self.logStateChanges == "onOff" and state == "onOffState") or (self.logStateChanges == "all-noWiFi" and state != "WiFi_rssi"):
								if state+'.ui' in dev.states:
									self.indiLOG.log(20,u'received "{}" {} to "{}"; ui="{}"'.format(dev.name, state, local[devId][state]["value"], local[devId][state]["uiValue"]) )
								else:
									self.indiLOG.log(20,u'received "{}" {} to "{}"'.format(dev.name, state, local[devId][state]["value"]) )

						changedOnly.append(dd)

						#if dev.id == 422345573: self.indiLOG.log(10, "adding status dev:{}; state:{} dd:{} to sensorValue".format(dev.name, state, dd ) )
						if  "displaySelect" in props and props["displaySelect"] == state:
							if "SupportsSensorValue" in props and props["SupportsSensorValue"]:
								#if dev.id == 422345573: self.indiLOG.log(10, "adding status dev:{}; added to sensorValue".format(dev.name ) )
								# sensorValue is a real in indigo: an int, string or bool from the device is refused ("must be real")
								xx = copy.copy(dd)
								xx["key"] = "sensorValue"
								try:
									if isinstance(xx["value"], bool): raise ValueError
									xx["value"] = float(xx["value"])
									changedOnly.append(xx)
								except Exception:
									if self.decideMyLog("Special"): self.indiLOG.log(10, "{}: {}={} is not a number, sensorValue not set".format(dev.name, state, dd["value"]))
							oneNew = True
					if oneNew and not (props["isRelay"] and onOffStateNotChanged):
						dd = {"key":"lastStatusChange", "value":dateString}
						changedOnly.append(dd)
					#self.indiLOG.log(10, "dev:{} updating states:{} ".format(devId, changedOnly))

					self.minMaxStats(dev, changedOnly) # min / max / average of temperature, humidity, lux ..
					self.energyDayStats(dev, changedOnly) # energy today / yesterday
					self.execUpdateStatesList(dev,changedOnly)

		except Exception as e:
				if	"{}".format(e).find("UnexpectedNullErrorxxxx") >-1: return
				self.indiLOG.log(40, "", exc_info=True)
		self.executeUpdateStatesDictActive = ""
		return

####-------------------------------------------------------------------------####
	def analogChangeIsSmall(self, state, new, old):
		try:
			old, new = float(old), float(new)
			return abs(new - old) <= max(abs(old) * _analogFixedPercent.get(state, self.analogChangePercent) / 100., _analogChangeMin[state])
		except Exception:
			return False

####-------------------------------------------------------------------------####
	def initTypedStates(self, dev):
		# a new device: first write must have the right type, not "", the sql logger creates the column type from it
		# Boolean --> False, Float/Number/Integer --> 0, String stays ""
		try:
			self.matchStateValueType(dev.deviceTypeId, "", "") # loads the types from Devices.xml
			initValue = {"boolean":False, "bool":False, "float":0.0, "number":0, "integer":0}
			chList = []
			for state, valueType in self.stateValueTypes.get(dev.deviceTypeId, {}).items():
				if valueType in initValue and state in dev.states and dev.states[state] in ["", None]:
					chList.append({"key":state, "value":initValue[valueType]})
			if chList != []: dev.updateStatesOnServer(chList)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def matchStateValueType(self, devTypeId, state, value):
		# convert the value to the type the state has in Devices.xml, eg int 0 for a Float state --> 0.0, "" for a Boolean state --> False
		# otherwise the sql logger creates eg an integer column for a new device and then fails on the first 12.5
		try:
			if not hasattr(self, "stateValueTypes"):
				self.stateValueTypes = {}
				try:
					root = ElementTree.parse(os.path.join(self.pathToPlugin, "Devices.xml")).getroot()
					for devXml in root.iter("Device"):
						types = {}
						for stateXml in devXml.iter("State"):
							vt = stateXml.find("ValueType")
							if vt is None: continue
							types[stateXml.get("id")] = (vt.text or "").strip().lower() or "string" # a <List> value type is a string
						self.stateValueTypes[devXml.get("id")] = types
				except Exception:
					self.indiLOG.log(40, "", exc_info=True)
			valueType = self.stateValueTypes.get(devTypeId, {}).get(state, "")
			if state == "sensorValue": valueType = "float" # built-in state, not in Devices.xml, indigo wants a real
			if   valueType == "float":
				if not isinstance(value, bool) and isinstance(value, (int, str)) and value != "": return float(value)
			elif valueType == "integer":
				if not isinstance(value, bool) and isinstance(value, (float, str)) and value != "": return int(float(value))
			elif valueType == "number":
				if isinstance(value, str) and value != "": return float(value)
			elif valueType == "string":
				if value is None: return ""
				if isinstance(value, (int, float)) and not isinstance(value, bool): return "{}".format(value) # a true/false value belongs in a Boolean state, not converted here
			elif valueType in ["boolean", "bool"]:
				if isinstance(value, str): return value.lower() in ["true", "1", "on", "yes"]
				if isinstance(value, (int, float)): return value != 0
		except Exception:
			pass # can not convert, write as is
		return value

####-------------------------------------------------------------------------####
	def execUpdateStatesList(self,dev,chList):
		try:

			if len(chList) ==0: return

			if self.indigoVersion >6:
				dev.updateStatesOnServer(chList)

			else:
				for uu in chList:
					dev.updateStateOnServer(uu["key"],uu["value"])


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "chList: {}".format(chList))



	####-----------------	 ---------
	def completePath(self,inPath):
		if len(inPath) == 0: return ""
		if inPath == " ":	 return ""
		if inPath[-1] !="/": inPath +="/"
		return inPath


####-------------------------------------------------------------------------####
	def writeJson(self,data, fName="", fmtOn=False ):
		try:

			if format:
				out = json.dumps(data, sort_keys=True, indent=2)
			else:
				out = json.dumps(data)

			try:
				if fName !="":
					f=self.openEncoding(fName,"w")
					f.write(out)
					f.close()
				return out
			except: pass

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return ""


####-------------------------------------------------------------------------####
	def fromTimeToDate(self, inTime):
		try:
			ret = datetime.datetime.fromtimestamp(inTime).strftime(_defaultDateStampFormat)
		except:
			ret = datetime.datetime.fromtimestamp(time.time()).strftime(_defaultDateStampFormat)
		return ret



########################################
########################################
####----checkPluginPath----
########################################
########################################
	####------ --------
	def checkPluginPath(self, pluginName, pathToPlugin):

		if pathToPlugin.find("/" + self.pluginName + ".indigoPlugin/") == -1:
			self.indiLOG.log(50,"--------------------------------------------------------------------------------------------------------------")
			self.indiLOG.log(50,"The pluginName is not correct, please reinstall or rename")
			self.indiLOG.log(50,"It should be   /Libray/....../Plugins/" + pluginName + ".indigoPlugin")
			p = max(0, pathToPlugin.find("/Contents/Server"))
			self.indiLOG.log(50,"It is: " + pathToPlugin[:p])
			self.indiLOG.log(50,"please check your download folder, delete old *.indigoPlugin files or this will happen again during next update")
			self.indiLOG.log(50,"---------------------------------------------------------------------------------------------------------------")
			self.sleep(100)
			return False
		return True

########################################
########################################
####-----------------  logging ---------
########################################
########################################

	####----------------- ---------
	def setLogfile(self, lgFile):
		self.logFileActive =lgFile
		if   self.logFileActive =="standard":	self.logFile = ""
		elif self.logFileActive =="indigo":		self.logFile = self.indigoPath.split("Plugins/")[0]+"Logs/"+self.pluginId+"/plugin.log"
		else:									self.logFile = self.indigoPreferencesPluginDir +"plugin.log"
		indigo.server.log("myLogSet setting parameters -- logFileActive= {}; logFile= {};  debug plugin:{}".format(self.logFileActive, self.logFile, self.debugLevel)  )



	####-----------------  check logfile sizes ---------
	def checkLogFiles(self):
		return
		try:
			self.lastCheckLogfile = time.time()
			if self.logFileActive =="standard": return

			fn = self.logFile.split(".log")[0]
			if os.path.isfile(fn + ".log"):
				fs = os.path.getsize(fn + ".log")
				if fs > self.maxLogFileSize:
					if os.path.isfile(fn + "-2.log"):
						os.remove(fn + "-2.log")
					if os.path.isfile(fn + "-1.log"):
						os.rename(fn + ".log", fn + "-2.log")
						os.remove(fn + "-1.log")
					os.rename(fn + ".log", fn + "-1.log")
					indigo.server.log(" reset logfile due to size > %.1f [MB]" %(self.maxLogFileSize/1024./1024.) )
		except	Exception:
				self.indiLOG.log(40, "", exc_info=True)


	####-----------------	 ---------
	def decideMyLog(self, msgLevel):
		try:
			if msgLevel	 == "all" or "all" in self.debugLevel:	 return True
			if msgLevel	 == ""	 and "all" not in self.debugLevel:	 return False
			if msgLevel in self.debugLevel:							 return True
			return False
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return False


	####-----------------	 ---------
	def setSqlLoggerIgnoreStatesAndVariables(self):
		try:
			if self.indigoVersion <  7.4:                             return
			if self.indigoVersion == 7.4 and self.indigoRelease == 0: return

			outOND  = ""
			outOffD = ""
			outONV  = ""
			outOffV = ""
			if self.decideMyLog("SQLSuppresslog"): self.indiLOG.log(10, "setSqlLoggerIgnoreStatesAndVariables settings:{} ".format( self.SQLLoggingEnable) )
			if not self.SQLLoggingEnable["devices"]: # switch sql logging off
					for dev in indigo.devices.iter(self.pluginId):
						# only these entries are added, the statistics states (option sqlNoStats) stay
						if statsSqlIgnore.mergeIgnore(dev, add=_sqlLoggerIgnoreStates.split(",")):
							outOffD += dev.name+"; "

			else:  # switch sql logging (back) on
					for dev in indigo.devices.iter(self.pluginId):
						### alsways set completely
						# only these entries are removed, the statistics states (option sqlNoStats) stay
						if statsSqlIgnore.mergeIgnore(dev, remove=_sqlLoggerIgnoreStates.split(",")):
							outOffD += dev.name+"; "



			if not self.SQLLoggingEnable["variables"]:

				for v in self.varExcludeSQLList:
					var = indigo.variables[v]
					sp = var.sharedProps
					if "sqlLoggerIgnoreChanges" in sp and sp["sqlLoggerIgnoreChanges"] == "true":
						continue
					outOffV += var.name+"; "
					sp["sqlLoggerIgnoreChanges"] = "true"
					var.replaceSharedPropsOnServer(sp)

			else:
				for v in self.varExcludeSQLList:
					var = indigo.variables[v]
					sp = var.sharedProps
					if "sqlLoggerIgnoreChanges" not in sp  or sp["sqlLoggerIgnoreChanges"] != "true":
						continue
					outONV += var.name+"; "
					sp["sqlLoggerIgnoreChanges"] = ""
					var.replaceSharedPropsOnServer(sp)

			if self.decideMyLog("SQLSuppresslog"):
				self.indiLOG.log(10, " \n\n")
				if outOffD !="":
					self.indiLOG.log(10, " switching off SQL logging for special devtypes/states:\n{}\n for devices:\n>>>{}<<<".format(json.dumps(_sqlLoggerIgnoreStates, sort_keys=True, indent=2), outOffD) )

				if outOND !="":
					self.indiLOG.log(10, " switching ON SQL logging for special states for devices: {}".format(outOND) )

				if outOffV !="":
					self.indiLOG.log(10, " switching off SQL logging for variables :{}".format(outOffV) )

				if outONV !="":
					self.indiLOG.log(10, " switching ON SQL logging for variables :{}".format(outONV) )
				self.indiLOG.log(10, "setSqlLoggerIgnoreStatesAndVariables settings end\n")



		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def readPopen(self, cmd):
		try:
			ret, err = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).communicate()
			return ret.decode('utf_8'), err.decode('utf_8')
		except Exception:
			self.indiLOG.log(40,"{} - {}".format(ret, err), exc_info=True)



##################################################################################################################
##################################################################################################################
##################################################################################################################
###################	 Listen section  receive data from SHELLY DEVICES via HTTP comm  #####################

####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####
	def isValidIP(self, ip0):
		if ip0 is None: return False
		ipx = ip0.split(".")
		if len(ipx) != 4:
			return False
		else:
			for ip in ipx:
				try:
					if int(ip) < 0 or  int(ip) > 255:
						return False
				except:
					return False
		return True

####-------------------------------------------------------------------------####
	def isValidMAC(self, MAC):
		if MAC is None:		return False
		if len(MAC) != 12:	return False
		return True

###################	 gen2 section  rpc devices (pro 3em ...): fill states, subscribe to device messages via websocket		 #################
####-------------------------------------------------------------------------####
	def isGen2(self, devId):
		try:	return _emptyProps[self.SHELLY[devId]["devTypeId"]].get("gen", 1) >= 2
		except:	return False

####-------------------------------------------------------------------------####
	def gen2TypeFromStatus(self, status):
		# for gen2/gen3 device ids we do not know: pick the type from the parts in Shelly.GetStatus
		comps = [comp.split(":")[0] for comp in status]
		if "presence" in comps or "presencezone" in comps:						return "shellygen2presence"
		if "em" in comps or "em1" in comps:										return "shellypro3em"
		if "cover" in comps:													return "shellygen2cover"
		if "rgb" in comps or "rgbw" in comps:									return "shellygen2rgbw"
		if "light" in comps:													return "shellygen2light"
		if "switch" in comps:													return "shellygen2switch"
		if "pm1" in comps:														return "shellygen2pm"
		if "smoke" in comps or "flood" in comps:								return "shellygen2alarm"
		if "temperature" in comps and "humidity" in comps:						return "shellyplusht"
		if "input" in comps:													return "shellygen2input"
		return ""

####-------------------------------------------------------------------------####
	def gen2ChildList(self, devTypeId, status):
		# number of children depends on the device: 3 phases (em:0) or n channels (em1:n), n switches
		nEm1	= len([comp for comp in status if comp.find("em1:") == 0])
		nSwitch	= len([comp for comp in status if comp.find("switch:") == 0])
		if devTypeId == "shellypro3em" and "em:0" in status:	return ["shellypro3em-child"] * 3
		if devTypeId == "shellypro3em" and nEm1 > 0:			return ["shellypro3em-child"] * nEm1
		if devTypeId == "shellygen2switch" and nSwitch > 0:	return ["shellygen2switch-child"] * (nSwitch - 1)
		for comp in ["cover", "light", "input"]: # one device per channel, parent = channel 0
			nComp = len([cc for cc in status if cc.find(comp+":") == 0])
			if devTypeId == "shellygen2"+comp and nComp > 1:	return ["shellygen2"+comp+"-child"] * (nComp - 1)
		try:	return _emptyProps[devTypeId]["childTypes_SplitDevices"]
		except:	return []

####-------------------------------------------------------------------------####
	def mapGen2Page(self, devId, page):
		# gen2 devices have no /status /settings pages, use the rpc methods instead
		if not self.isGen2(devId): return page
		if page == "status" and self.gen2StatusMethod(devId) == "Shelly.GetComponents": return _gen2ComponentsPage
		return _gen2Pages.get(page, page)

####-------------------------------------------------------------------------####
	def gen2StatusMethod(self, devId):
		# Shelly.GetStatus, or Shelly.GetComponents for devices with dynamic components (presence zones) that GetStatus leaves out
		try:	return _emptyProps[self.SHELLY[devId]["devTypeId"]].get("gen2StatusMethod", "Shelly.GetStatus")
		except:	return "Shelly.GetStatus"

####-------------------------------------------------------------------------####
	def gen2ComponentsToStatus(self, data):
		# Shelly.GetComponents answer {"components":[{"key":"presencezone:200","status":{..}},..]} --> {"presencezone:200":{..},..} like Shelly.GetStatus
		if not isinstance(data, dict) or not isinstance(data.get("components"), list): return data
		return {comp["key"]:comp.get("status", {}) for comp in data["components"] if isinstance(comp, dict) and "key" in comp}

####-------------------------------------------------------------------------####
	def gen2FetchComponents(self, ipNumber):
		# all pages of Shelly.GetComponents (status only), returned in Shelly.GetStatus format
		status = {}
		offset = 0
		for ii in range(10):
			data, retCode = self.execShellySend(ipNumber, _gen2ComponentsPage + ("&offset={}".format(offset) if offset > 0 else ""))
			if retCode != "0" or not isinstance(data, dict) or not isinstance(data.get("components"), list):
				if status == {}: return data, retCode if retCode != "0" else "no components"
				break
			status.update(self.gen2ComponentsToStatus(data))
			offset += len(data["components"])
			if len(data["components"]) == 0 or offset >= data.get("total", 0): break
		return status, "0"

####-------------------------------------------------------------------------####
	def fillGen2Status(self, data, dev, page):
		try:
			devID = str(dev.id)
			if page == "settings": # = Shelly.GetDeviceInfo
				if "profile" in data and "profile" in dev.states:				self.addToStatesUpdateDict(devID, "profile", 		data["profile"])
				if "ver" 	 in data and "firmware" in dev.states:				self.addToStatesUpdateDict(devID, "firmware", 		data["ver"])
				if "model" 	 in data and "model" in dev.states:					self.addToStatesUpdateDict(devID, "model", 			data["model"])
				return

			if page != "status": return

			# profile, model, firmware come from Shelly.GetDeviceInfo, ask for it if still missing
			if "model" in dev.states and dev.states["model"] == "" and time.time() - self.SHELLY[dev.id].get("gen2InfoRequested", 0) > 600:
				self.SHELLY[dev.id]["gen2InfoRequested"] = time.time()
				self.addToShellyPollerQueue(dev.id, "settings", calledFrom="fillGen2Status")

			# split off children are created with the first full status (has "sys"), also covers manually added devices
			if self.SHELLY[dev.id]["children"] == {} and "sys" in data:
				childList = self.gen2ChildList(dev.deviceTypeId, data)
				if childList != []:
					with self.gen2ChildLock:
						if self.SHELLY[dev.id]["children"] == {}:
							self.createShellyChildDevice(dev, dev.deviceTypeId, self.SHELLY[dev.id]["MAC"], self.SHELLY[dev.id]["ipNumber"], dev.name, childList=childList)
							dev = indigo.devices[dev.id]

			childDevs = {}  # devNo(1,2,3) --> child dev
			for childType in self.SHELLY[dev.id]["children"]:
				for devNo in self.SHELLY[dev.id]["children"][childType]:
					try:	childDevs[int(devNo)] = indigo.devices[self.SHELLY[dev.id]["children"][childType][devNo]]
					except:	pass

			basic = {}
			if "sys" in data and "uptime" in data["sys"]: basic["uptime"] = data["sys"]["uptime"]
			for devX in [dev] + list(childDevs.values()):
				self.fillbasicProps(basic, devX, 0) # sets lastMessageFromDevice, expired, upFor

			if "cloud" in data and "connected" in data["cloud"] and "cloud" in dev.states:
																				self.addToStatesUpdateDict(devID, "cloud", 			"connected" if data["cloud"]["connected"] else "disconnected")
			if "wifi" in data and data["wifi"].get("rssi") is not None and "WiFi_rssi" in dev.states:
																				self.addToStatesUpdateDict(devID, "WiFi_rssi", 		data["wifi"]["rssi"], decimalPlaces=0)
			if "sys" in data and "available_updates" in data["sys"] and "software_update_available" in dev.states:
				updates = data["sys"]["available_updates"]
				self.addToStatesUpdateDict(devID, "software_update_available", "YES: {}".format(updates["stable"].get("version","")) if "stable" in updates else "is up to date")
			if "temperature:0" in data and data["temperature:0"].get("tC") is not None and "Temperature_internal" in dev.states:
				x, xui = self.convTemp(data["temperature:0"]["tC"], "C")
				self.addToStatesUpdateDict(devID, "Temperature_internal", x, uiValue=xui, decimalPlaces=self.tempDigits)

			# sensors (plus h&t): same states and min/max handling as the gen1 devices
			if "temperature:0" in data and data["temperature:0"].get("tC") is not None and "Temperature" in dev.states:
				self.fillSensor(dev, {"tmp":{"tC":data["temperature:0"]["tC"]}}, "tmp", "Temperature")
			if "humidity:0" in data and data["humidity:0"].get("rh") is not None:
				for devX in [dev] + list(childDevs.values()):
					if "Humidity" in devX.states: self.fillSensor(devX, {"hum":{"value":data["humidity:0"]["rh"]}}, "hum", "Humidity")
			if "devicepower:0" in data:
				battery = data["devicepower:0"].get("battery", {})
				for devX in [dev] + list(childDevs.values()):
					if battery.get("percent") is not None and "batteryLevel"   in devX.states:	self.addToStatesUpdateDict(str(devX.id), "batteryLevel",	battery["percent"])
					if battery.get("V")       is not None and "batteryVoltage" in devX.states:	self.addToStatesUpdateDict(str(devX.id), "batteryVoltage",	battery["V"], decimalPlaces=2)
				if "external" in data["devicepower:0"] and "externalPower" in dev.states:
																				self.addToStatesUpdateDict(devID, "externalPower", "Yes" if data["devicepower:0"]["external"].get("present", False) else "No")

			if "em:0" in data: # triphase profile: totals on parent, phase a/b/c on child 1/2/3
				em  = data["em:0"]
				emd = data.get("emdata:0", {})
				self.fillGen2Meter(dev, {"power":em.get("total_act_power"), "apparentPower":em.get("total_aprt_power"), "current":em.get("total_current"), "currentN":self.neutralCurrent(dev, em),
										"energy":emd.get("total_act"), "energyReturned":emd.get("total_act_ret")})
				if "neutralErrors" in dev.states and dev.pluginProps.get("neutralCurrent", "device") != "off":
					self.addToStatesUpdateDict(devID, "neutralErrors", ", ".join(em.get("n_errors") or []) or "none")
				for devNo, phase in [(1,"a_"), (2,"b_"), (3,"c_")]:
					if devNo not in childDevs: continue
					self.fillGen2Meter(childDevs[devNo], {"power":em.get(phase+"act_power"), "apparentPower":em.get(phase+"aprt_power"), "voltage":em.get(phase+"voltage"), "current":em.get(phase+"current"),
										"powerFactor":em.get(phase+"pf"), "frequency":em.get(phase+"freq"), "energy":emd.get(phase+"total_act_energy"), "energyReturned":emd.get(phase+"total_act_ret_energy")})

			elif "em1:0" in data: # monophase profile: 3 independent channels on child 1/2/3, sum on parent
				totals = {}
				for devNo in range(1, 1 + len([comp for comp in data if comp.find("em1:") == 0])):
					em1  = data.get("em1:{}".format(devNo-1))
					em1d = data.get("em1data:{}".format(devNo-1), {})
					if em1 is None: continue
					values = {"power":em1.get("act_power"), "apparentPower":em1.get("aprt_power"), "voltage":em1.get("voltage"), "current":em1.get("current"),
								"powerFactor":em1.get("pf"), "frequency":em1.get("freq"), "energy":em1d.get("total_act_energy"), "energyReturned":em1d.get("total_act_ret_energy")}
					for key in ["power", "apparentPower", "current", "energy", "energyReturned"]:
						if values[key] is not None: totals[key] = totals.get(key, 0.) + values[key]
					if devNo in childDevs: self.fillGen2Meter(childDevs[devNo], values)
				self.fillGen2Meter(dev, totals)

			if "switch:0" in data and "relay" in dev.states and data["switch:0"].get("output") is not None: # pro em-50 contactor output
																				self.addToStatesUpdateDict(devID, "relay", "On" if data["switch:0"]["output"] else "Off")

			if dev.deviceTypeId == "shellygen2switch": # parent = switch:0, child n = switch:n
				for devNo, devX in [(0, dev)] + sorted(childDevs.items()):
					sw = data.get("switch:{}".format(devNo))
					if not isinstance(sw, dict): continue
					if "output" in sw: self.fillSwitch(devX, sw, "output")
					self.fillGen2Meter(devX, {"power":sw.get("apower"), "voltage":sw.get("voltage"), "current":sw.get("current"), "powerFactor":sw.get("pf"), "frequency":sw.get("freq"),
										"energy":(sw.get("aenergy") or {}).get("total")}, setOnOff=False)
					if isinstance(sw.get("temperature"), dict) and sw["temperature"].get("tC") is not None and "Temperature_internal" in devX.states:
						x, xui = self.convTemp(sw["temperature"]["tC"], "C")
						self.addToStatesUpdateDict(str(devX.id), "Temperature_internal", x, uiValue=xui, decimalPlaces=self.tempDigits)
					inp = data.get("input:{}".format(devNo))
					if isinstance(inp, dict) and inp.get("state") is not None and "input" in devX.states:
						self.addToStatesUpdateDict(str(devX.id), "input", "on" if inp["state"] else "off")

			# covers, dimmers, inputs: parent = channel 0, child n = channel n
			for comp, devType in [("cover", "shellygen2cover"), ("light", "shellygen2light"), ("input", "shellygen2input")]:
				if dev.deviceTypeId != devType: continue
				for devNo, devX in [(0, dev)] + sorted(childDevs.items()):
					values = data.get("{}:{}".format(comp, devNo))
					if not isinstance(values, dict): continue
					if   comp == "cover":	self.fillGen2Cover(devX, values)
					elif comp == "light":	self.fillGen2Light(devX, values)
					elif comp == "input":	self.fillGen2Input(devX, values)

			if dev.deviceTypeId == "shellygen2rgbw":
				for comp in ["rgbw:0", "rgb:0"]:
					if isinstance(data.get(comp), dict):
						self.SHELLY[dev.id]["gen2RgbComp"] = comp.split(":")[0] # rgb or rgbw, used for the actions
						self.fillGen2Light(dev, data[comp])
						break

			if dev.deviceTypeId == "shellygen2pm" and isinstance(data.get("pm1:0"), dict):
				pm = data["pm1:0"]
				self.fillGen2Meter(dev, {"power":pm.get("apower"), "voltage":pm.get("voltage"), "current":pm.get("current"), "frequency":pm.get("freq"),
										"energy":(pm.get("aenergy") or {}).get("total"), "energyReturned":(pm.get("ret_aenergy") or {}).get("total")})

			if dev.deviceTypeId == "shellygen2presence":
				self.fillGen2Presence(dev, data)

			if dev.deviceTypeId == "shellyevcharger":
				self.fillGen2Charger(dev, data)

			if dev.deviceTypeId == "shellygen2alarm":
				for comp in ["smoke:0", "flood:0"]:
					if not isinstance(data.get(comp), dict): continue
					alarm = data[comp].get("alarm")
					if "alarmType" in dev.states:											self.addToStatesUpdateDict(devID, "alarmType", comp.split(":")[0])
					if data[comp].get("mute") is not None and "mute" in dev.states:		self.addToStatesUpdateDict(devID, "mute", bool(data[comp]["mute"]))
					if alarm is not None:
						self.addToStatesUpdateDict(devID, "onOffState", bool(alarm), uiValue="ALARM" if alarm else "ok")
						dev.updateStateImageOnServer(indigo.kStateImageSel.SensorTripped if alarm else indigo.kStateImageSel.SensorOn)

		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "data {} ".format(data))
		return

####-------------------------------------------------------------------------####
	def fillGen2Presence(self, dev, data):
		# presencezone:200 {"id":200,"value":true/false,"num_objects":n} (200 = main zone, more zones 201..), illuminance:0 {"illumination":"dark|twilight|bright"}
		try:
			devID = str(dev.id)
			zones = sorted([int(comp.split(":")[1]) for comp in data if comp.find("presencezone:") == 0 and isinstance(data[comp], dict) and comp.split(":")[1].isdigit()])
			if zones != []:
				main = data["presencezone:{}".format(200 if 200 in zones else zones[0])]
				due  = False # regular update (device edit) writes everything, also numObjects in enter / leave mode
				if main.get("value") is not None:
					present = bool(main["value"])
					self.SHELLY[dev.id]["presenceOn"] = present
					if present:		self.gen2PresenceArmLiveTrack(dev.id)
					elif "trackedObjects" in dev.states and dev.states["trackedObjects"] != 0:
						self.SHELLY[dev.id]["presenceObjects"] = []
						self.SHELLY[dev.id]["presencePosWritten"] = {}
						self.addToStatesUpdateDict(devID, "trackedObjects", 0)
						self.addToStatesUpdateDict(devID, "objectPositions", "")
					if dev.states.get("onOffState") != present: dev.updateStateImageOnServer(indigo.kStateImageSel.MotionSensorTripped if present else indigo.kStateImageSel.MotionSensor)
					self.addToStatesUpdateDict(devID, "onOffState", present, uiValue="present" if present else "absent")
				if main.get("num_objects") is not None and "numObjects" in dev.states:
					# enter / leave mode: number of persons only written when the room becomes empty or occupied, not for every person
					present  = bool(main.get("value", main["num_objects"] > 0))
					oldState = dev.states.get("onOffState", None)
					regular  = self.SHELLY[dev.id].get("regularUpdateSeconds", 0)
					due      = regular > 0 and time.time() - self.SHELLY[dev.id].get("presenceRegularWrite", 0) >= regular - 5
					if due: self.SHELLY[dev.id]["presenceRegularWrite"] = time.time()
					if due or dev.pluginProps.get("presenceUpdates", "enterLeave") != "enterLeave" or oldState != present or int(main["num_objects"]) == 0:
																				self.addToStatesUpdateDict(devID, "numObjects", int(main["num_objects"]))
				self.gen2PresenceEasyTrigger(dev, main)
				if "zones" in dev.states:
					text = []
					for zz in zones:
						zone = data["presencezone:{}".format(zz)]
						if dev.pluginProps.get("presenceUpdates", "enterLeave") == "enterLeave":	text.append("{}:{}".format(zz, "present" if zone.get("value") else "absent"))
						else:																		text.append("{}:{}({})".format(zz, "present" if zone.get("value") else "absent", zone.get("num_objects", "?")))
					self.addToStatesUpdateDict(devID, "zones", ", ".join(text))
			if isinstance(data.get("illuminance:0"), dict):
				ill = data["illuminance:0"]
				if ill.get("illumination") is not None and "illumination" in dev.states:	self.addToStatesUpdateDict(devID, "illumination", ill["illumination"])
				if ill.get("lux") is not None and "lux" in dev.states:					self.fillSensor(dev, {"lux":{"value":ill["lux"]}}, "lux", "lux")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def neutralCurrent(self, dev, em):
		# device edit option neutralCurrent: "device" = n_current (only meters with a neutral current sensor, else null), "calc" = from the 3 phases, "off"
		# calc: vector sum of the phase currents, phases 0 / -120 / +120 deg, each shifted by its power factor angle (assumed lagging = inductive);
		# negative active power (export) turns the current by 180 deg. an estimate: lead / lag is not known
		try:
			mode = dev.pluginProps.get("neutralCurrent", "device")
			if mode == "off":		return None
			if mode == "device":	return em.get("n_current")
			re_, im_ = 0., 0.
			for phase, angle in [("a_", 0.), ("b_", -120.), ("c_", 120.)]:
				amps = em.get(phase+"current")
				if amps is None: return None
				pf   = em.get(phase+"pf")
				phi  = math.acos(min(1., abs(float(pf)))) if pf is not None else 0.
				if float(em.get(phase+"act_power") or 0) < 0: angle += 180.
				ang  = math.radians(angle) - phi
				re_ += float(amps) * math.cos(ang)
				im_ += float(amps) * math.sin(ang)
			return round(math.hypot(re_, im_), 3)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return None

####-------------------------------------------------------------------------####
	def fillGen2Charger(self, dev, data):
		# EV charger: virtual components owned by service:0
		# boolean:200 start charging, enum:200 charger state, number:200 current limit A, number:201 session energy kWh, number:202 session duration min
		# object:200 {"total_power","total_current","total_act_energy" (Wh), "phase_a|b|c":{"voltage","current","power"}}, service:0 "errors":[..] when there are any
		try:
			devID = str(dev.id)
			def val(comp):
				return data[comp].get("value") if isinstance(data.get(comp), dict) else None
			start	= val("boolean:200")
			state	= val("enum:200")
			if start is not None and "startCharging" in dev.states:	self.addToStatesUpdateDict(devID, "startCharging", bool(start))
			if state is not None and "chargerState" in dev.states:
				self.addToStatesUpdateDict(devID, "chargerState", state, uiValue=_evChargerStates.get(state, state))
			if start is not None or state is not None:
				if start is None: start = dev.states.get("startCharging", False)
				if state is None: state = dev.states.get("chargerState", "")
				isOn = bool(start) or state == "charger_charging"
				uiValue = _evChargerStates.get(state, state) if state != "" else ("on" if isOn else "off")
				if dev.states.get("onOffState") != isOn or dev.states.get("onOffState.ui", "") != uiValue:
					self.addToStatesUpdateDict(devID, "onOffState", isOn, uiValue=uiValue)
					if   state.find("fault") > -1:	image = indigo.kStateImageSel.SensorTripped
					elif isOn:						image = indigo.kStateImageSel.PowerOn
					else:							image = indigo.kStateImageSel.PowerOff
					dev.updateStateImageOnServer(image)
			self.chargerRestoreCurrent(dev, data, val("number:200"))
			for comp, state, digits, unit in [("number:200", "currentLimit", 0, "A"), ("number:201", "sessionEnergy", 2, "kWh"), ("number:202", "sessionDuration", 0, "min")]:
				x = val(comp)
				if x is None or state not in dev.states: continue
				x = round(float(x), digits)
				if digits == 0: x = int(x) # Number states: 6, not 6.0
				self.addToStatesUpdateDict(devID, state, x, uiValue="{:.{}f}[{}]".format(x, digits, unit), decimalPlaces=digits)
			obj = val("object:200")
			if isinstance(obj, dict):
				self.fillGen2Meter(dev, {"power":obj.get("total_power"), "current":obj.get("total_current"), "energy":obj.get("total_act_energy")}, setOnOff=False)
				for phase, ab in [("phase_a", "A"), ("phase_b", "B"), ("phase_c", "C")]:
					pp = obj.get(phase)
					if not isinstance(pp, dict): continue
					for key, state, digits, unit in [("voltage", "voltage", self.voltageDigits, "V"), ("current", "current", self.currentDigits, "A"), ("power", "power", self.powerDigits, "W")]:
						if pp.get(key) is None or state+ab not in dev.states: continue
						x = round(float(pp[key]), digits)
						self.addToStatesUpdateDict(devID, state+ab, x, uiValue="{:.{}f}[{}]".format(x, digits, unit), decimalPlaces=digits)
			svc = data.get("service:0")
			if isinstance(svc, dict) and "errors" in dev.states:
				errors = svc.get("errors") or []
				if not isinstance(errors, list): errors = [errors]
				self.addToStatesUpdateDict(devID, "errors", ", ".join(["{}".format(ee) for ee in errors]) if errors != [] else "none")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def chargerRestoreCurrent(self, dev, data, limit):
		# the charger does not store the current limit (number:200 persisted false, default 8A): a restart may reset it.
		# once per charger boot (sys uptime < 10 min): send the last limit before the restart (= state currentLimit, not yet overwritten) or a fixed value
		try:
			mode = dev.pluginProps.get("evc_restoreMode", "last")
			if mode == "off" or limit is None: return
			try:	uptime = float(data["sys"]["uptime"])
			except:	return
			if uptime > 600: return
			# boot time from the same snapshot (unixtime - uptime): stays the same also when the status part is old
			try:	boot = int(float(data["sys"]["unixtime"]) - uptime)
			except:	return
			if abs(boot - self.SHELLY[dev.id].get("evcRestoreBoot", 0)) < 60: return # this boot already done
			self.SHELLY[dev.id]["evcRestoreBoot"] = boot
			if mode == "fixed":
				try:	target = int(float(dev.pluginProps.get("evc_restoreAmps", "16")))
				except:	return
			else:
				try:	target = int(float(dev.states.get("currentLimit", 0)))
				except:	return
			if not 6 <= target <= 32 or int(float(limit)) == target: return
			self.indiLOG.log(20, "{}: charger restarted {:.0f} sec ago, current limit is {}A, setting it back to {}A".format(dev.name, uptime, int(float(limit)), target))
			threading.Thread(target=self.gen2ChargerSend, args=(dev, "rpc/Number.Set?id=200&value={}".format(target), dev.id), daemon=True).start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def actionControlGen2Charger(self, action, dev, queueID):
		# on = start charging, off = stop charging (boolean:200 of the charger service)
		try:
			if   action.deviceAction == indigo.kDimmerRelayAction.TurnOn:	on = True
			elif action.deviceAction == indigo.kDimmerRelayAction.TurnOff:	on = False
			elif action.deviceAction == indigo.kDimmerRelayAction.Toggle:	on = not dev.states.get("onOffState", False)
			else:
				self.indiLOG.log(30, "{}: action {} not supported for the EV charger".format(dev.name, action.deviceAction))
				return
			self.gen2ChargerSend(dev, "rpc/Boolean.Set?id=200&value={}".format("true" if on else "false"), queueID)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2ChargerSend(self, dev, page, queueID):
		if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: {} sending {}".format(dev.name, page))
		jData, retCode = self.execShellySend(self.SHELLY[queueID]["ipNumber"], page, timeoutMax=5)
		ok = retCode == "0" and not (isinstance(jData, dict) and "code" in jData)
		if not ok: self.indiLOG.log(30, "{}: {} not successful, ret:{} {}".format(dev.name, page, retCode[:50], jData))
		self.addToShellyPollerQueue(queueID, "status", now=True, calledFrom="gen2ChargerSend")
		return ok

####-------------------------------------------------------------------------####
	def gen2PresenceEasyTrigger(self, dev, main):
		# state easyTrigger for simple triggers: firstEntered (0 --> occupied), lastLeft (--> empty), personEntered / personLeft (count up / down while occupied)
		# from presence value and num_objects of the main zone, whatever path they come from (websocket, mqtt, action, polling). first data after start only sets the reference
		try:
			if "easyTrigger" not in dev.states: return
			num = main.get("num_objects")
			try:	num = int(num) if num is not None else None
			except:	num = None
			present = main.get("value")
			if present is None and num is not None: present = num > 0
			if present is None: return
			present = bool(present)
			dd = self.SHELLY[dev.id]
			oldP, oldN = dd.get("easyPresent"), dd.get("easyCount")
			dd["easyPresent"] = present
			if num is not None: dd["easyCount"] = num
			if oldP is None: return
			event = ""
			if   present and not oldP:	event = "firstEntered"
			elif oldP and not present:	event = "lastLeft"
			elif present and num is not None and oldN is not None and num != oldN and num > 0 and oldN > 0:
				event = "personEntered" if num > oldN else "personLeft"
			if event == "": return
			if dev.states["easyTrigger"] == event: dev.updateStateOnServer("easyTrigger", "none") # same event again: a change is needed to fire the trigger
			self.addToStatesUpdateDict(str(dev.id), "easyTrigger", event)
			if "easyTriggerTime" in dev.states: self.addToStatesUpdateDict(str(dev.id), "easyTriggerTime", datetime.datetime.now().strftime(_defaultDateStampFormat))
			if self.decideMyLog("WebSocket") or self.decideMyLog("MQTT"): self.indiLOG.log(10, "presence {}: easyTrigger {} (persons {} --> {})".format(dev.name, event, oldN, num))
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2HasWebhooks(self, devId):
		try:	return _emptyProps[self.SHELLY[devId]["devTypeId"]].get("gen2Webhooks", []) != []
		except:	return False

####-------------------------------------------------------------------------####
	def gen2Rpc(self, ipNumber, method, params=None, timeoutMax=5):
		# rpc call w params as json values in the url (GET)
		page = "rpc/" + method
		if params: page += "?" + "&".join("{}={}".format(key, urlQuote(json.dumps(params[key], separators=(",",":")), safe="")) for key in params)
		return self.execShellySend(ipNumber, page, timeoutMax=timeoutMax)

####-------------------------------------------------------------------------####
	def gen2PushWebhooksThread(self, devId):
		# gen2+ "actions": create / update the webhooks on the device that call the plugin http listener (like gen1 action urls)
		# only hooks named indigo_.. are touched, others set up by the user stay
		try:
			if devId not in self.SHELLY or not self.gen2HasWebhooks(devId): return
			if self.SHELLY[devId].get("webhookPushActive", False): return
			self.SHELLY[devId]["webhookPushActive"] = True
			name	 = indigo.devices[devId].name
			if not self.isValidIP(self.IndigoServerIPNumber):
				self.indiLOG.log(30, "actions push {}: set the ip number of the indigo server in plugin config first".format(name))
				return
			ipNumber = self.SHELLY[devId]["ipNumber"]
			base	 = "http://{}:{}/?".format(self.IndigoServerIPNumber, self.portOfIndigoServer)
			status, retCode = self.gen2FetchComponents(ipNumber)
			if retCode != "0" or not isinstance(status, dict):
				self.indiLOG.log(30, "actions push {}: device not answering".format(name))
				return
			wanted = {}
			for event, comp, query in _emptyProps[self.SHELLY[devId]["devTypeId"]]["gen2Webhooks"]:
				if not self.gen2WebhookWanted(devId, event): continue
				for key in status:
					if key.split(":")[0] != comp or key.find(":") == -1: continue
					cid = int(key.split(":")[1])
					wanted["indigo_{}_{}".format(event.replace(".", "_"), cid)] = {"event":event, "cid":cid, "url":base + query + "&cid={}".format(cid)}
			hooks, retCode = self.gen2Rpc(ipNumber, "Webhook.List")
			if retCode != "0" or not isinstance(hooks, dict) or "hooks" not in hooks:
				self.indiLOG.log(30, "actions push {}: Webhook.List not answered: {}".format(name, "{}".format(hooks)[:200]))
				return
			nNew = nUpd = nDel = nOk = 0
			errors = []
			have = {}
			for hook in hooks["hooks"]:
				if "{}".format(hook.get("name", "")).find("indigo_") == 0: have[hook["name"]] = hook
			for hookName, want in sorted(wanted.items()):
				if hookName in have:
					hook = have[hookName]
					if hook.get("enable") and hook.get("urls") == [want["url"]] and hook.get("event") == want["event"] and hook.get("cid") == want["cid"]:
						nOk += 1
						continue
					ret, retCode = self.gen2Rpc(ipNumber, "Webhook.Update", {"id":hook["id"], "enable":True, "urls":[want["url"]]})
					if retCode == "0" and isinstance(ret, dict) and "rev" in ret: nUpd += 1
					else: errors.append("{}: {}".format(hookName, "{}".format(ret)[:100]))
				else:
					ret, retCode = self.gen2Rpc(ipNumber, "Webhook.Create", {"cid":want["cid"], "enable":True, "event":want["event"], "name":hookName, "urls":[want["url"]]})
					if retCode == "0" and isinstance(ret, dict) and "id" in ret: nNew += 1
					else: errors.append("{}: {}".format(hookName, "{}".format(ret)[:100]))
			for hookName in have:
				if hookName in wanted: continue
				ret, retCode = self.gen2Rpc(ipNumber, "Webhook.Delete", {"id":have[hookName]["id"]})
				if retCode == "0": nDel += 1
			if errors != []:
				self.indiLOG.log(30, "actions push {}: not accepted: {}".format(name, "; ".join(errors)))
			else:
				self.indiLOG.log(20, "actions push {}: {} new, {} updated, {} removed, {} already set; device calls {}".format(name, nNew, nUpd, nDel, nOk, base[:-2]))
				if "lastSuccessfullConfigPush" in indigo.devices[devId].states:
					self.addToStatesUpdateDict(str(devId), "lastSuccessfullConfigPush", datetime.datetime.now().strftime(_defaultDateStampFormat))
					self.executeUpdateStatesDict(onlyDevID=devId, calledFrom="gen2PushWebhooksThread")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		finally:
			try:	self.SHELLY[devId]["webhookPushActive"] = False
			except:	pass
		return

####-------------------------------------------------------------------------####
	def gen2WebhookWanted(self, devId, event):
		# device edit choices: presenceUpdates enterLeave (default) / count / off, illuminationUpdates (default on)
		try:	props = indigo.devices[devId].pluginProps
		except:	props = {}
		mode = props.get("presenceUpdates", "enterLeave")
		if event == "presencezone.presence":	return mode in ["enterLeave", "count"]
		if event == "presencezone.counter":		return mode == "count"
		if event == "illuminance.change":		return "{}".format(props.get("illuminationUpdates", True)).lower() not in ["false", "0", "no"]
		return True

####-------------------------------------------------------------------------####
	def gen2HttpAction(self, dev, data):
		# call from a device action (webhook): ?presence=true&cid=200 / ?numObjects=2&cid=200 / ?illumination=dark&cid=0  --> same path as a websocket status message
		try:
			# events also come by websocket / mqtt. an action url can arrive later than the next mqtt message and would set an old value again. only used when those are silent
			if time.time() - self.SHELLY[dev.id].get("gen2LastLive", 0) < _gen2LiveSeconds: return
			query = data.split("?", 1)[1] if data.find("?") > -1 else data.lstrip("/")
			values = {}
			for item in query.split("&"):
				if item.find("=") > -1:
					key, value = item.split("=", 1)
					values[key] = urlUnquote(value)
			cid = values.get("cid", "0")
			params = {}
			if "presence" in values:		params["presencezone:{}".format(cid)] = {"value":values["presence"].lower() in ["true", "1", "on"]}
			if "numObjects" in values:
				try:	params.setdefault("presencezone:{}".format(cid), {})["num_objects"] = int(float(values["numObjects"]))
				except:	pass
			if "illumination" in values:	params["illuminance:{}".format(cid)] = {"illumination":values["illumination"]}
			if "presence" in values and "action_from_device" in dev.states:	self.addToStatesUpdateDict(str(dev.id), "action_from_device", query[:100]) # only enter / leave, not count or light level changes
			if params == {}: return
			self.gen2MergeStatus(dev.id, params)
			self.SHELLY[dev.id]["gen2LastSent"] = 0 # no rate limit for actions
			self.gen2FlushStatus(dev.id)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2PresenceUpdateSeconds(self, devId):
		# device edit "positions of persons (live tracking)": 0 = off
		try:	return int(indigo.devices[devId].pluginProps.get("positionUpdateSeconds", "10"))
		except:	return 0

####-------------------------------------------------------------------------####
	def gen2PresenceArmLiveTrack(self, devId):
		# Presence.LiveTrack runs for 60 secs on the device, then stops: ask again every 50 secs while someone is in the room
		try:
			if self.gen2PresenceUpdateSeconds(devId) <= 0: return
			if time.time() - self.SHELLY[devId].get("liveTrackArmed", 0) < 50: return
			self.SHELLY[devId]["liveTrackArmed"] = time.time()
			ipNumber = self.SHELLY[devId]["ipNumber"]
			threading.Thread(name=u'self.liveTrack', target=self.execShellySend, args=(ipNumber, "rpc/Presence.LiveTrack", 5), daemon=True).start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2PresenceTrack(self, devId, objects):
		# track event: [{"id":4, "x":-0.45, "y":0.65, "z":0.06, "minz":1.81, "maxz":1.88}, ..] x = sideways, y = away from the sensor [m]
		try:
			if devId not in self.SHELLY or devId not in indigo.devices: return
			dev = indigo.devices[devId]
			if "trackedObjects" not in dev.states: return
			every = self.gen2PresenceUpdateSeconds(devId)
			if every <= 0: return
			if self.SHELLY[devId].get("presenceOn", True): self.gen2PresenceArmLiveTrack(devId)
			objs = []
			for obj in objects if isinstance(objects, list) else []:
				try:	x, y = float(obj["x"]), float(obj["y"])
				except:	continue
				objs.append({"id":obj.get("id", "?"), "x":x, "y":y, "dist":math.sqrt(x*x + y*y), "angle":math.degrees(math.atan2(x, y))})
			objs.sort(key=lambda o: o["dist"])
			self.SHELLY[devId]["presenceObjects"] = objs
			sinceWrite = time.time() - self.SHELLY[devId].get("presenceStatesWritten", 0)
			if sinceWrite < every: return
			old = self.SHELLY[devId].get("presencePosWritten", {})
			moved = len(objs) != len(old) or any(o["id"] not in old or math.hypot(o["x"] - old[o["id"]][0], o["y"] - old[o["id"]][1]) > _presenceMinMoveMeters for o in objs)
			if not moved and sinceWrite < _analogRefreshSeconds: return
			self.SHELLY[devId]["presenceStatesWritten"] = time.time()
			self.SHELLY[devId]["presencePosWritten"] = {o["id"]:(o["x"], o["y"]) for o in objs}
			devID = str(devId)
			self.addToStatesUpdateDict(devID, "trackedObjects", len(objs))
			self.addToStatesUpdateDict(devID, "objectPositions", ", ".join("{}: {:.1f}m {:.0f}°".format(o["id"], o["dist"], o["angle"]) for o in objs))
			if objs != []:
				near = objs[0]
				self.addToStatesUpdateDict(devID, "nearestDistance",	round(near["dist"], 2),		uiValue="{:.2f} m".format(near["dist"]), decimalPlaces=2)
				self.addToStatesUpdateDict(devID, "nearestAngle",		round(near["angle"], 0),	uiValue="{:.0f}°".format(near["angle"]), decimalPlaces=0)
				self.addToStatesUpdateDict(devID, "nearestX",			round(near["x"], 2),		uiValue="{:.2f} m".format(near["x"]), decimalPlaces=2)
				self.addToStatesUpdateDict(devID, "nearestY",			round(near["y"], 2),		uiValue="{:.2f} m".format(near["y"]), decimalPlaces=2)
			with self.gen2CacheLock: self.SHELLY[devId]["gen2Pending"] = True # goes to indigo in one call together w the other states at the next flush
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def fillGen2Common(self, dev, values):
		# power meter and temperature, same keys in switch, cover, light, rgb(w)
		self.fillGen2Meter(dev, {"power":values.get("apower"), "voltage":values.get("voltage"), "current":values.get("current"), "powerFactor":values.get("pf"),
								"frequency":values.get("freq"), "energy":(values.get("aenergy") or {}).get("total")}, setOnOff=False)
		if isinstance(values.get("temperature"), dict) and values["temperature"].get("tC") is not None and "Temperature_internal" in dev.states:
			x, xui = self.convTemp(values["temperature"]["tC"], "C")
			self.addToStatesUpdateDict(str(dev.id), "Temperature_internal", x, uiValue=xui, decimalPlaces=self.tempDigits)
		return

####-------------------------------------------------------------------------####
	def fillGen2Cover(self, dev, cover):
		# cover:n  {"state":"open|closed|opening|closing|stopped|calibrating", "current_pos":0..100 (only when calibrated), "last_direction":"open|close", "apower":..}
		try:
			devID = str(dev.id)
			state = cover.get("state", "")
			if "coverState" in dev.states and state != "":							self.addToStatesUpdateDict(devID, "coverState", state)
			if "lastDirection" in dev.states and cover.get("last_direction"):		self.addToStatesUpdateDict(devID, "lastDirection", cover["last_direction"])
			pos = cover.get("current_pos")
			if pos is None: # not calibrated, only open / closed is known
				if   state == "open":	pos = 100
				elif state == "closed":	pos = 0
			if pos is not None:
				pos = int(pos)
				self.addToStatesUpdateDict(devID, "brightnessLevel", pos, uiValue="{:d}%".format(pos))
				self.addToStatesUpdateDict(devID, "onOffState", pos > 0)
				dev.updateStateImageOnServer(indigo.kStateImageSel.DimmerOn if pos > 0 else indigo.kStateImageSel.DimmerOff)
			self.fillGen2Common(dev, cover)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def fillGen2Light(self, dev, light):
		# light:n {"output":true, "brightness":0..100, "apower":..} ; rgb:0 / rgbw:0 also have "rgb":[r,g,b] 0..255 and "white":0..255
		try:
			devID = str(dev.id)
			ison = light.get("output")
			if ison is not None:
				self.fillSwitch(dev, {"output":ison}, "output")
				dev.updateStateImageOnServer(indigo.kStateImageSel.DimmerOn if ison else indigo.kStateImageSel.DimmerOff)
			on = 1 if ison else 0
			if light.get("brightness") is not None:
				brightness = int(light["brightness"] + 0.4) * on
				self.addToStatesUpdateDict(devID, "brightnessLevel", brightness, uiValue="{:d}%".format(brightness))
			if isinstance(light.get("rgb"), list) and len(light["rgb"]) == 3:
				for state, value in zip(["redLevel", "greenLevel", "blueLevel"], light["rgb"]):
					if state in dev.states: self.addToStatesUpdateDict(devID, state, int(value * 100. / 255. + 0.4) * on)
			if light.get("white") is not None and "whiteLevel" in dev.states:
				self.addToStatesUpdateDict(devID, "whiteLevel", int(light["white"] * 100. / 255. + 0.4) * on)
			self.fillGen2Common(dev, light)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def fillGen2Input(self, dev, inp):
		# input:n {"state":true/false} switch mode, {"state":null} button mode (then only events, see gen2WsEvent), {"percent":..} analog
		try:
			devID = str(dev.id)
			if inp.get("state") is not None:
				self.addToStatesUpdateDict(devID, "onOffState", bool(inp["state"]))
				if "input" in dev.states: self.addToStatesUpdateDict(devID, "input", "on" if inp["state"] else "off")
				dev.updateStateImageOnServer(indigo.kStateImageSel.SensorOn if inp["state"] else indigo.kStateImageSel.SensorOff)
			if inp.get("percent") is not None and "analogPercent" in dev.states:
				self.addToStatesUpdateDict(devID, "analogPercent", round(float(inp["percent"]), 1), decimalPlaces=1)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def fillGen2Meter(self, dev, values, setOnOff=True):
		try:
			devID = str(dev.id)
			formats = {	"power":			[self.powerDigits,		"W"],
						"apparentPower":	[self.powerDigits,		"VA"],
						"voltage":			[self.voltageDigits,	"V"],
						"current":			[self.currentDigits,	"A"],
						"currentN":			[self.currentDigits,	"A"],
						"powerFactor":		[2,						""],
						"frequency":		[1,						"Hz"],
						"energy":			[self.energyDigits,		"Wh"],
						"energyReturned":	[self.energyDigits,		"Wh"]}
			for state in values:
				if values[state] is None or state not in dev.states: continue
				digits, unit = formats[state]
				x = round(float(values[state]), digits)
				self.addToStatesUpdateDict(devID, state, x, uiValue="{:.{}f}[{}]".format(x, digits, unit) if unit != "" else "{:.{}f}".format(x, digits), decimalPlaces=digits)

			if setOnOff and values.get("power") is not None and "onOffState" in dev.states and dev.deviceTypeId not in _onlineOnOffDevTypes:
				isOn = values["power"] != 0
				if dev.states["onOffState"] != isOn:
					self.addToStatesUpdateDict(devID, "onOffState", isOn)
					dev.updateStateImageOnServer(indigo.kStateImageSel.PowerOn if isOn else indigo.kStateImageSel.PowerOff)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
			self.indiLOG.log(40, "values {} ".format(values))
		return


####-------------------------------------------------------------------------####
####  websocket subscription:
####  connect to ws://ip/rpc and send one rpc request with our "src". From then on the device sends
####  NotifyStatus (changed values), NotifyFullStatus and NotifyEvent messages on that channel.
####  messages are merged into the last full status and handed to the regular message queue as page "status".
####-------------------------------------------------------------------------####
	def startGen2WsListener(self, devId):
		try:
			if not self.gen2SubscribeWs: 									return
			if devId == 0 or devId not in self.SHELLY: 						return
			if self.SHELLY[devId]["isChild"] or not self.isGen2(devId):		return
			if self.SHELLY[devId].get("mqttConnected", False):				return # device sends over MQTT, no websocket needed; restarted when MQTT drops
			if self.SHELLY[devId]["wsState"] == "running" and "wsThread" in self.SHELLY[devId] and self.SHELLY[devId]["wsThread"].is_alive(): return
			self.SHELLY[devId]["wsState"] 			= "running"
			self.SHELLY[devId]["wsThreadNumber"] 	= time.time()
			self.SHELLY[devId]["wsThread"] 			= threading.Thread(name=u'self.gen2WsThread', target=self.gen2WsThread, args=(devId, self.SHELLY[devId]["wsThreadNumber"]))
			self.SHELLY[devId]["wsThread"].daemon 	= True
			self.SHELLY[devId]["wsThread"].start()
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2WsKeepRunning(self, devId, threadNumber):
		try:
			if self.quitNow != "" or self.pluginState == "stop" or not self.gen2SubscribeWs:	return False
			if devId not in self.SHELLY: 														return False
			if self.SHELLY[devId]["wsThreadNumber"] != threadNumber: 							return False # newer thread started
			if self.SHELLY[devId].get("mqttConnected", False):									return False # MQTT delivers the same messages
			return self.SHELLY[devId]["wsState"] == "running" and self.SHELLY[devId]["deviceEnabled"]
		except:
			return False

####-------------------------------------------------------------------------####
	def gen2WsSetConnected(self, devId, connected):
		try:
			self.SHELLY[devId]["wsConnected"] = connected
			if devId in indigo.devices and "wsSubscription" in indigo.devices[devId].states:
				self.addToStatesUpdateDict(str(devId), "wsSubscription", "connected" if connected else ("off, using MQTT" if self.SHELLY[devId].get("mqttConnected", False) else "disconnected"))
				self.executeUpdateStatesDict(onlyDevID=devId, calledFrom="gen2WsSetConnected")
		except Exception:
			pass
		return

####-------------------------------------------------------------------------####
	def gen2WsThread(self, devId, threadNumber):
		retryWait = 5
		try:
			if self.decideMyLog("WebSocket"): self.indiLOG.log(10, "gen2WsThread starting for devId:{}; ip#:{}".format(devId, self.SHELLY[devId]["ipNumber"]))
			while self.gen2WsKeepRunning(devId, threadNumber):
				ipNumber = self.SHELLY[devId]["ipNumber"]
				reason = ""
				sock = None
				if self.isValidIP(ipNumber):
					try:
						sock, buf = self.wsConnect(ipNumber, self.portOfShellyDevices)
						retryWait = 5
						self.gen2WsSetConnected(devId, True)
						if self.decideMyLog("WebSocket"): self.indiLOG.log(10, "gen2WsThread subscribed to messages from devId:{}; ip#:{}".format(devId, ipNumber))
						reason = self.gen2WsReadLoop(devId, threadNumber, sock, buf, ipNumber)
					except Exception as e:
						reason = "{}".format(e)
					self.wsClose(sock)
					if self.SHELLY.get(devId, {}).get("wsConnected", False): self.gen2WsSetConnected(devId, False)
					if self.decideMyLog("WebSocket"): self.indiLOG.log(10, "gen2WsThread devId:{}; ip#:{} disconnected: {}; retry in {} secs".format(devId, ipNumber, reason, retryWait))
					if reason.find("authentication") > -1: retryWait = 600
				waitStart = time.time()
				while time.time() - waitStart < retryWait and self.gen2WsKeepRunning(devId, threadNumber):
					time.sleep(1)
				retryWait = min(retryWait*2, 300)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		try:
			if self.SHELLY[devId]["wsThreadNumber"] == threadNumber: self.gen2WsSetConnected(devId, False)
			if self.decideMyLog("WebSocket"): self.indiLOG.log(10, "gen2WsThread stopped for devId:{}".format(devId))
		except: pass
		return

####-------------------------------------------------------------------------####
	def gen2WsReadLoop(self, devId, threadNumber, sock, buf, ipNumber):
		lastRx 		= time.time()
		lastPing 	= time.time()
		fragments	= b""
		authTried	= False
		request		= {"id":1, "src":self.wsSrc, "method":self.gen2StatusMethod(devId)}
		if request["method"] == "Shelly.GetComponents": request["params"] = {"include":["status"]}
		self.wsSendFrame(sock, 0x1, json.dumps(request).encode("utf-8"))

		while self.gen2WsKeepRunning(devId, threadNumber):
			if self.SHELLY[devId]["ipNumber"] != ipNumber: return "ip number changed"
			try:
				data = sock.recv(65536)
				if not data: return "closed by device"
				buf.extend(data)
				lastRx = time.time()
			except socket.timeout:
				pass

			while True:
				frame = self.wsParseFrame(buf)
				if frame is None: break
				fin, opcode, payload = frame
				if   opcode == 0x9: self.wsSendFrame(sock, 0xA, payload); continue # ping --> pong
				elif opcode == 0xA: continue
				elif opcode == 0x8: return "close frame from device"
				elif opcode not in [0x0, 0x1]: continue
				fragments += payload
				if not fin: continue
				try:
					msg = json.loads(fragments.decode("utf-8"))
				except Exception:
					self.indiLOG.log(30, "gen2 websocket ip#:{} bad message: {}".format(ipNumber, fragments[:200]))
					fragments = b""
					continue
				fragments = b""
				if self.decideMyLog("WebSocket"): self.indiLOG.log(10, "gen2 websocket ip#:{} received: {}".format(ipNumber, msg))

				if "error" in msg:
					if msg["error"].get("code") == 401 and not authTried and len(self.passwordOfShellyDevices) > 0:
						authTried = True
						request["id"] += 1
						request["auth"] = self.gen2DigestAuth(msg["error"].get("message", "{}"))
						self.wsSendFrame(sock, 0x1, json.dumps(request).encode("utf-8"))
						continue
					if msg["error"].get("code") == 401: return "authentication failed, check password in plugin config"
					self.indiLOG.log(30, "gen2 websocket ip#:{} rpc error: {}".format(ipNumber, msg["error"]))
					continue

				self.gen2MergeMessage(devId, msg)

			now = time.time()
			self.gen2FlushStatus(devId)

			# keep alive: ping when quiet, give up when nothing came back
			if now - lastRx > 30 and now - lastPing > 30:
				self.wsSendFrame(sock, 0x9, b"shellyDirect")
				lastPing = now
			if now - lastRx > 95: return "no data from device for 95 secs"
		return "stopped"

####-------------------------------------------------------------------------####
####  shared by websocket and mqtt: merge the device messages into the last full status (self.SHELLY[devId]["gen2Cache"])
####-------------------------------------------------------------------------####
	def gen2MergeMessage(self, devId, msg):
		# msg is a json rpc answer (Shelly.GetStatus) or notification (NotifyStatus, NotifyFullStatus, NotifyEvent)
		if not isinstance(msg, dict): return
		if devId in self.SHELLY: self.SHELLY[devId]["gen2LastLive"] = time.time()
		if "result" in msg and isinstance(msg["result"], dict):
			self.gen2MergeStatus(devId, self.gen2ComponentsToStatus(msg["result"]), full=True)
		elif "method" in msg:
			params = msg.get("params", {})
			if   msg["method"] == "NotifyFullStatus":	self.gen2MergeStatus(devId, params, full=True)
			elif msg["method"] == "NotifyStatus":		self.gen2MergeStatus(devId, params)
			elif msg["method"] == "NotifyEvent":		self.gen2WsEvent(devId, params.get("events", []))
		return

####-------------------------------------------------------------------------####
	def gen2MergeStatus(self, devId, params, full=False):
		with self.gen2CacheLock:
			if devId not in self.SHELLY: return
			dd = self.SHELLY[devId]
			if full or not isinstance(dd.get("gen2Cache"), dict): dd["gen2Cache"] = {}
			cache = dd["gen2Cache"]
			for comp in params:
				if comp == "ts": continue
				if isinstance(params[comp], dict) and isinstance(cache.get(comp), dict): cache[comp].update(params[comp])
				else:																	 cache[comp] = copy.deepcopy(params[comp])
				if comp == "sys" and isinstance(params[comp], dict) and isinstance(params[comp].get("uptime"), (int, float)):
					dd["gen2UptimeAt"] = time.time() # sys.uptime is only sent w a full status, it is moved forward on flush
			dd["gen2Pending"] = True
		return

####-------------------------------------------------------------------------####
	def gen2FlushStatus(self, devId):
		# hand over to the regular message queue, not more often than gen2WsMinUpdateSeconds
		with self.gen2CacheLock:
			if devId not in self.SHELLY: return
			dd = self.SHELLY[devId]
			if not dd.get("gen2Pending", False) or dd.get("gen2Cache", {}) == {}: return
			if time.time() - dd.get("gen2LastSent", 0) < self.gen2WsMinUpdateSeconds: return
			data = copy.deepcopy(dd["gen2Cache"])
			if isinstance(data.get("sys"), dict) and isinstance(data["sys"].get("uptime"), (int, float)) and dd.get("gen2UptimeAt", 0) > 0:
				# cached uptime is from the last full status (eg 7h00), add the time since then, otherwise upFor jumps back and forth vs polling
				data["sys"]["uptime"] = data["sys"]["uptime"] + int(time.time() - dd["gen2UptimeAt"])
			dd["gen2Pending"]	= False
			dd["gen2LastSent"]	= time.time()
			ipNumber			= dd["ipNumber"]
		self.addtoAnalyzePollerQueue({"shellyIndigoDevNumber":devId, "page":"status", "ipNumber":ipNumber, "data":data})
		return

####-------------------------------------------------------------------------####
	def gen2WsEvent(self, devId, events):
		try:
			out = ""
			for event in events:
				if event.get("component", "") == "presence" and event.get("event", "") == "track": # presence gen4 live tracking, every second
					self.gen2PresenceTrack(devId, event.get("object", []))
					continue
				if event.get("component", "").split(":")[0] in _noActionFromDeviceComps: continue # same event also comes as action url, 2 different texts would flip the state each time
				out += "{}:{};".format(event.get("component", ""), event.get("event", ""))
			if out == "": return
			touched = set() # one combined state update per device
			if self.decideMyLog("WebSocket") or self.decideMyLog("MQTT"): self.indiLOG.log(10, "gen2 devId:{} event: {}".format(devId, out))
			if "action_from_device" in indigo.devices[devId].states:
				self.addToStatesUpdateDict(str(devId), "action_from_device", out.strip(";"))
				touched.add(devId)
			# button events (single_push, double_push, long_push ..) of input:n go to lastEvent of the device for channel n
			for event in events:
				comp = event.get("component", "")
				if comp.find("input:") != 0 or event.get("event", "") in ["", "toggle"]: continue
				devX = self.gen2ChannelDev(devId, int(comp.split(":")[1]))
				if devX is None or "lastEvent" not in devX.states: continue
				self.addToStatesUpdateDict(str(devX.id), "lastEvent", event["event"])
				if "lastEventTime" in devX.states: self.addToStatesUpdateDict(str(devX.id), "lastEventTime", datetime.datetime.now().strftime(_defaultDateStampFormat))
				touched.add(devX.id)
			for touchedId in touched: self.executeUpdateStatesDict(onlyDevID=touchedId, calledFrom="gen2WsEvent")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def gen2ChannelDev(self, devId, channel):
		# channel 0 = parent, channel n = child with devNo n
		try:
			if channel == 0: return indigo.devices[devId]
			for childType in self.SHELLY[devId]["children"]:
				if str(channel) in self.SHELLY[devId]["children"][childType]:
					return indigo.devices[self.SHELLY[devId]["children"][childType][str(channel)]]
		except Exception:
			pass
		return None

####-------------------------------------------------------------------------####
	def gen2DigestAuth(self, challenge):
		# shelly gen2 rpc digest auth, user is always admin
		if not isinstance(challenge, dict): challenge = json.loads(challenge)
		realm	= challenge["realm"]
		nonce	= challenge["nonce"]
		nc		= challenge.get("nc", 1)
		cnonce	= random.randint(1, 2**31)
		ha1		= hashlib.sha256("admin:{}:{}".format(realm, self.passwordOfShellyDevices).encode("utf-8")).hexdigest()
		ha2		= hashlib.sha256(b"dummy_method:dummy_uri").hexdigest()
		resp	= hashlib.sha256("{}:{}:{}:{}:auth:{}".format(ha1, nonce, nc, cnonce, ha2).encode("utf-8")).hexdigest()
		return {"realm":realm, "username":"admin", "nonce":nonce, "cnonce":cnonce, "response":resp, "algorithm":"SHA-256"}

####-------------------------------------------------------------------------####
####  mqtt: the plugin is the broker (miniMqttBroker.py). set on the shelly device: MQTT enable, server = indigo-ip:port,
####  "RPC status notifications over MQTT" on. the device then publishes <prefix>/events/rpc (same NotifyStatus/NotifyEvent
####  messages as the websocket) and, if enabled, <prefix>/status/<component> (full component status)
####-------------------------------------------------------------------------####
	def startMqttBroker(self):
		try:
			self.stopMqttBroker()
			if not self.gen2MqttBroker: return
			if miniMqttBroker is None:
				self.indiLOG.log(40, "MQTT broker: miniMqttBroker.py is missing in the plugin, please reinstall")
				return
			if self.gen2MqttPort == self.portOfIndigoServer:
				self.indiLOG.log(40, "MQTT broker: port {} is also the http listener port, please use a different port".format(self.gen2MqttPort))
				return
			broker = miniMqttBroker.MqttBroker(port=self.gen2MqttPort, user=self.gen2MqttUser, password=self.gen2MqttPassword)
			broker.on_connect		= self.mqttOnConnect
			broker.on_disconnect	= self.mqttOnDisconnect
			broker.on_message		= self.mqttOnMessage
			broker.on_idle			= self.mqttOnIdle
			broker.start()
			self.mqttBroker = broker
			self.indiLOG.log(20, "MQTT broker for gen2 devices listening on port:{}".format(self.gen2MqttPort))
		except Exception as e:
			self.indiLOG.log(40, "MQTT broker could not start on port:{}, error:{}".format(self.gen2MqttPort, e))
			self.mqttBroker = None
		return

####-------------------------------------------------------------------------####
	def stopMqttBroker(self):
		try:
			if self.mqttBroker is not None:
				self.mqttBroker.stop()
				self.mqttBroker = None
				self.indiLOG.log(20, "MQTT broker stopped")
			for devId in list(self.SHELLY):
				if self.SHELLY[devId].get("mqttConnected", False): self.gen2SetMqttConnected(devId, False)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def actionControlGen2(self, action, dev, queueID):
		# gen2+ dimmers, covers, color lights. relays go to actionControlGen2Switch. channel id = 0 for the parent, devNo for a child
		try:
			devType = dev.deviceTypeId.replace("-child", "")
			if devType == "shellyevcharger":
				self.actionControlGen2Charger(action, dev, queueID)
				return
			if devType not in ["shellygen2light", "shellygen2cover", "shellygen2rgbw"]:
				self.actionControlGen2Switch(action, dev, queueID)
				return
			channel	= int(dev.pluginProps.get("devNo", 0)) if dev.pluginProps["isChild"] else 0
			da		= indigo.kDimmerRelayAction
			level	= int(dev.states.get("brightnessLevel", 0) or 0)
			if   action.deviceAction == da.SetBrightness:	level = int(action.actionValue)
			elif action.deviceAction == da.BrightenBy:		level = min(100, level + int(action.actionValue))
			elif action.deviceAction == da.DimBy:			level = max(0,   level - int(action.actionValue))
			if   devType == "shellygen2cover":
				if   action.deviceAction == da.TurnOn:		page = "rpc/Cover.Open?id={}".format(channel)
				elif action.deviceAction == da.TurnOff:		page = "rpc/Cover.Close?id={}".format(channel)
				elif action.deviceAction == da.Toggle:		page = "rpc/Cover.{}?id={}".format("Close" if dev.states.get("onOffState", False) else "Open", channel)
				elif action.deviceAction in [da.SetBrightness, da.BrightenBy, da.DimBy]:
															page = "rpc/Cover.GoToPosition?id={}&pos={}".format(channel, level)
				else: page = ""
			else:
				method = "Light"
				if devType == "shellygen2rgbw": method = "RGBW" if self.SHELLY[queueID].get("gen2RgbComp", "rgbw") == "rgbw" else "RGB"
				base = "rpc/{}.Set?id={}".format(method, channel)
				if   action.deviceAction == da.TurnOn:		page = base + "&on=true"
				elif action.deviceAction == da.TurnOff:		page = base + "&on=false"
				elif action.deviceAction == da.Toggle:		page = base + "&on={}".format("false" if dev.states.get("onOffState", False) else "true")
				elif action.deviceAction in [da.SetBrightness, da.BrightenBy, da.DimBy]:
					page = base + ("&on=true&brightness={}".format(level) if level > 0 else "&on=false")
				elif action.deviceAction == da.SetColorLevels and devType == "shellygen2rgbw":
					# indigo levels are 0..100, the device wants rgb 0..255 and white 0..255
					values = action.actionValue
					rgb = [int(float(values.get(key, dev.states.get(key, 0)) or 0) * 2.55 + 0.5) for key in ["redLevel", "greenLevel", "blueLevel"]]
					page = base + "&on=true&rgb={}".format(urlQuote(json.dumps(rgb, separators=(",",":"))))
					if method == "RGBW" and "whiteLevel" in values: page += "&white={}".format(int(float(values["whiteLevel"]) * 2.55 + 0.5))
				else: page = ""
			if page == "":
				self.indiLOG.log(30, "{}: action {} not supported for this device".format(dev.name, action.deviceAction))
				return
			# dimmer not calibrated: device refuses brightness (code -109), send on only; try brightness again after 1 hour
			if "&brightness=" in page and time.time() - self.SHELLY[queueID].get("gen2NotCalibrated", 0) < 3600:
				page = page.split("&brightness=")[0]
			if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: {} sending {}".format(dev.name, page))
			jData, retCode = self.execShellySend(self.SHELLY[queueID]["ipNumber"], page, timeoutMax=5)
			if "&brightness=" in page and isinstance(jData, dict) and jData.get("code") == -109 and "calibrat" in str(jData.get("message", "")).lower():
				self.SHELLY[queueID]["gen2NotCalibrated"] = time.time()
				self.indiLOG.log(30, "{}: dimmer output is not calibrated, brightness ignored, only switching on. Calibrate it in the Shelly app".format(dev.name))
				page = page.split("&brightness=")[0]
				jData, retCode = self.execShellySend(self.SHELLY[queueID]["ipNumber"], page, timeoutMax=5)
			if retCode != "0" or (isinstance(jData, dict) and "code" in jData):
				self.indiLOG.log(30, "{}: {} not successful, ret:{} {}".format(dev.name, page, retCode[:50], jData))
			self.addToShellyPollerQueue(queueID, "status", now=True, calledFrom="actionControlGen2")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def actionControlGen2Switch(self, action, dev, queueID):
		# gen2 relays: rpc Switch.Set, switch id = 0 for the parent, devNo for a child
		try:
			if   action.deviceAction == indigo.kDimmerRelayAction.TurnOn:	on = True
			elif action.deviceAction == indigo.kDimmerRelayAction.TurnOff:	on = False
			elif action.deviceAction == indigo.kDimmerRelayAction.Toggle:	on = not dev.states.get("onOffState", False)
			else:
				self.indiLOG.log(30, "{}: action {} not supported for gen2 devices".format(dev.name, action.deviceAction))
				return
			switchId = int(dev.pluginProps.get("devNo", 0)) if dev.pluginProps["isChild"] else 0
			page = "rpc/Switch.Set?id={}&on={}".format(switchId, "true" if on else "false")
			if self.decideMyLog("Actions"): self.indiLOG.log(10, "ACTIONS: {} sending {}".format(dev.name, page))
			jData, retCode = self.execShellySend(self.SHELLY[queueID]["ipNumber"], page, timeoutMax=5)
			if retCode != "0":
				self.indiLOG.log(30, "{}: switch {} not successful, ret:{}".format(dev.name, "on" if on else "off", retCode[:50]))
			else:
				self.fillSwitch(dev, {"output":on}, "output")
				self.executeUpdateStatesDict(onlyDevID=dev.id, calledFrom="actionControlGen2Switch")
			self.addToShellyPollerQueue(queueID, "status", now=True, calledFrom="actionControlGen2Switch")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def mqttFindDevId(self, clientIp, clientId):
		# by ip# of the connection, else by mac in the client id (default client id = device id
		# gen2: shellypro3em-c8f09e8abcde = full mac, gen1: shellyplug-DB2913 = last 6 of mac)
		mac = clientId.rsplit("-", 1)[-1].replace(":", "").upper()
		for byMac in [False, True]:
			for devId in list(self.SHELLY):
				if devId == 0 or self.SHELLY[devId]["isChild"]: continue
				if not byMac and self.SHELLY[devId]["ipNumber"] == clientIp: 												return devId
				if byMac and len(mac) in [6, 12] and self.SHELLY[devId]["MAC"].replace(":", "").upper().endswith(mac):		return devId
		return 0

####-------------------------------------------------------------------------####
	def gen2SetMqttConnected(self, devId, connected):
		# gen2+: while MQTT is connected the websocket is closed (gen2WsKeepRunning), when MQTT drops the websocket starts again
		try:
			wasConnected = self.SHELLY[devId].get("mqttConnected", False)
			self.SHELLY[devId]["mqttConnected"] = connected
			if self.isGen2(devId) and wasConnected != connected:
				if self.decideMyLog("MQTT") or self.decideMyLog("WebSocket"):
					self.indiLOG.log(10, "devId:{} MQTT {}, websocket {}".format(devId, "connected" if connected else "disconnected", "closes" if connected else "starts again"))
				if not connected: self.startGen2WsListener(devId)
			if devId in indigo.devices and "mqttConnection" in indigo.devices[devId].states:
				self.addToStatesUpdateDict(str(devId), "mqttConnection", "connected" if connected else "disconnected")
				self.executeUpdateStatesDict(onlyDevID=devId, calledFrom="gen2SetMqttConnected")
		except Exception:
			pass
		return

####-------------------------------------------------------------------------####
	def mqttOnConnect(self, clientIp, clientId):
		try:
			devId = self.mqttFindDevId(clientIp, clientId)
			if devId > 0:
				if self.decideMyLog("MQTT"): self.indiLOG.log(10, "MQTT client connected ip#:{}, client id:{}, devId:{}".format(clientIp, clientId, devId))
				self.gen2SetMqttConnected(devId, True)
				return
			# not known yet: probe it like the scan does, a gen2 device then gets created
			if clientIp in self.ignoredIPNumbers: return
			if time.time() - self.mqttUnknownProbed.get(clientIp, 0) < 600: return
			self.mqttUnknownProbed[clientIp] = time.time()
			self.indiLOG.log(20, "MQTT client ip#:{}, client id:{} has no indigo device, probing it".format(clientIp, clientId))
			self.initShelly(0, "", clientIp, startPoller=True)
			self.addToShellyPollerQueue(0, "settings", calledFrom="mqttOnConnect")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def mqttOnDisconnect(self, clientIp, clientId, reason):
		try:
			devId = self.mqttFindDevId(clientIp, clientId)
			if self.decideMyLog("MQTT"): self.indiLOG.log(10, "MQTT client disconnected ip#:{}, client id:{}, devId:{}, reason:{}".format(clientIp, clientId, devId, reason))
			if devId > 0: self.gen2SetMqttConnected(devId, False)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def mqttOnMessage(self, clientIp, clientId, topic, payload):
		try:
			if self.decideMyLog("MQTT"): self.indiLOG.log(10, "MQTT ip#:{}, topic:{}, payload:{}".format(clientIp, topic, payload[:300]))
			devId = self.mqttFindDevId(clientIp, clientId)
			if devId == 0: return
			if not self.SHELLY[devId].get("mqttConnected", False): self.gen2SetMqttConnected(devId, True) # device was created after it connected
			if not self.isGen2(devId):
				self.mqttGen1Message(devId, topic, payload)
				return
			if topic.endswith("/online"): return
			try:	data = json.loads(payload.decode("utf-8"))
			except:	return
			if not isinstance(data, dict): return
			if   topic.endswith("/events/rpc"):	self.gen2MergeMessage(devId, data)
			elif topic.find("/status/") > -1:		self.gen2MergeStatus(devId, {topic.rsplit("/", 1)[1]: data})
			else: return
			self.gen2FlushStatus(devId)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def mqttGen1Message(self, devId, topic, payload):
		# gen1 topics: shellies/<id>/info = the full /status json every mqtt update period (set to 30 secs by the push),
		#	shellies/<id>/relay/0 = on/off right away, relay/0/power, relay/0/energy, input/0, online, announce ..
		# info goes the same way as a polled status, on/off changes trigger a status poll (action urls also report them)
		try:
			parts = topic.split("/")
			if len(parts) < 3 or parts[0] != "shellies": return
			sub = "/".join(parts[2:])
			if sub == "info":
				try:	data = json.loads(payload.decode("utf-8"))
				except:	return
				if not isinstance(data, dict): return
				self.addtoAnalyzePollerQueue({"shellyIndigoDevNumber":devId, "page":"status", "ipNumber":self.SHELLY[devId]["ipNumber"], "data":data})
				return
			if len(parts) == 4 and parts[2] in ["relay", "roller", "light", "white", "color", "input"]:
				value = payload.decode("utf-8", "replace")
				last = self.SHELLY[devId].setdefault("mqttGen1Last", {})
				changed = sub in last and last[sub] != value
				last[sub] = value
				if changed and time.time() - self.SHELLY[devId].get("mqttGen1LastPoll", 0) > 2:
					self.SHELLY[devId]["mqttGen1LastPoll"] = time.time()
					self.addToShellyPollerQueue(devId, "status", now=True, calledFrom="mqttGen1Message")
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
	def mqttOnIdle(self, clientIp, clientId):
		# changes that came in faster than gen2WsMinUpdateSeconds are sent from here
		try:
			devId = self.mqttFindDevId(clientIp, clientId)
			if devId > 0: self.gen2FlushStatus(devId)
		except Exception:
			self.indiLOG.log(40, "", exc_info=True)
		return

####-------------------------------------------------------------------------####
####  minimal websocket client (rfc6455), no extra python package needed
####-------------------------------------------------------------------------####
	def wsConnect(self, ipNumber, port):
		sock = socket.create_connection((ipNumber, int(port)), timeout=5)
		try:
			key = base64.b64encode(os.urandom(16)).decode("ascii")
			req = "GET /rpc HTTP/1.1\r\nHost: {}:{}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {}\r\nSec-WebSocket-Version: 13\r\n\r\n".format(ipNumber, port, key)
			sock.sendall(req.encode("ascii"))
			resp = b""
			while b"\r\n\r\n" not in resp:
				chunk = sock.recv(4096)
				if not chunk:			raise IOError("connection closed during websocket handshake")
				resp += chunk
				if len(resp) > 16384:	raise IOError("websocket handshake answer too long")
			header, rest = resp.split(b"\r\n\r\n", 1)
			statusLine = header.split(b"\r\n")[0]
			if statusLine.find(b" 101") == -1: raise IOError("websocket handshake rejected: {}".format(statusLine))
			accept = base64.b64encode(hashlib.sha1((key + _wsGUID).encode("ascii")).digest())
			if header.find(accept) == -1: raise IOError("websocket handshake bad Sec-WebSocket-Accept")
			sock.settimeout(1)
			return sock, bytearray(rest)
		except Exception:
			self.wsClose(sock)
			raise

####-------------------------------------------------------------------------####
	def wsSendFrame(self, sock, opcode, payload):
		header = bytearray([0x80 | opcode])
		ln = len(payload)
		if   ln < 126:		header.append(0x80 | ln)
		elif ln < 65536:	header.append(0x80 | 126); header += struct.pack(">H", ln)
		else:				header.append(0x80 | 127); header += struct.pack(">Q", ln)
		mask = os.urandom(4)	# client frames must be masked
		header += mask
		sock.sendall(bytes(header) + bytes(bytearray(b ^ mask[ii % 4] for ii, b in enumerate(bytearray(payload)))))

####-------------------------------------------------------------------------####
	def wsParseFrame(self, buf):
		# returns (fin, opcode, payload) and removes the frame from buf, or None if no complete frame yet
		if len(buf) < 2: return None
		fin    = buf[0] & 0x80 != 0
		opcode = buf[0] & 0x0F
		masked = buf[1] & 0x80 != 0
		ln     = buf[1] & 0x7F
		pos    = 2
		if ln == 126:
			if len(buf) < 4: return None
			ln = struct.unpack(">H", bytes(buf[2:4]))[0]
			pos = 4
		elif ln == 127:
			if len(buf) < 10: return None
			ln = struct.unpack(">Q", bytes(buf[2:10]))[0]
			pos = 10
		if masked:
			if len(buf) < pos + 4: return None
			mask = buf[pos:pos+4]
			pos += 4
		if len(buf) < pos + ln: return None
		payload = bytes(buf[pos:pos+ln])
		if masked: payload = bytes(bytearray(b ^ mask[ii % 4] for ii, b in enumerate(bytearray(payload))))
		del buf[:pos+ln]
		return fin, opcode, payload

####-------------------------------------------------------------------------####
	def wsClose(self, sock):
		if sock is None: return
		try:	self.wsSendFrame(sock, 0x8, b"")
		except:	pass
		try:	sock.close()
		except:	pass
		return

###################	 gen2 section  end		 #################


####-------------------------------------------------------------------------####
	def startHTTPListening(self):
		try:
			self.indiLOG.log(10, "..  starting HTTP listener on port:{} ".format(self.portOfIndigoServer) )

			self.httpThread = threading.Thread(name='daemon_server', target=self.start_HTTP_server, args=(self.portOfIndigoServer,) )
			self.httpThread.setDaemon(True) # Set as a daemon so it will be killed once the main thread is dead.
			self.httpThread.start()


		except Exception:
			self.indiLOG.log(40, "", exc_info=True)

####-------------------------------------------------------------------------####
	def start_HTTP_server(self, port):
		'''Start a simple webserver serving path on port'''
		httpd = HTTPServer(('', port), RequestHandler)
		httpd.serve_forever()

####-------------------------------------------------------------------------####
	def openEncoding(self, ff, readOrWrite):

		if sys.version_info[0]  > 2:
			return open( ff, readOrWrite, encoding="utf-8")
		else:
			return codecs.open( ff ,readOrWrite, "utf-8")



####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####
####-------------------------------------------------------------------------####

## try = python 2.7 ;  except:  python3
try:
	from BaseHTTPServer import BaseHTTPRequestHandler
except:
	from http.server import BaseHTTPRequestHandler
try:
	from BaseHTTPServer import HTTPServer
except:
	from http.server import HTTPServer



class RequestHandler(BaseHTTPRequestHandler):
	def do_HEAD(self):
		if indigo.activePlugin.decideMyLog("HTTPlistener"): indigo.activePlugin.indiLOG.log(10, "RequestHandler  doHead ip{} , path:{}".format(self.client_address, self.path))
		return

	def do_GET(self):
		self.send_response(200)
		self.send_header('Content-type', 'text/plain')
		self.wfile.flush()
		try:
			if indigo.activePlugin.decideMyLog("HTTPlistener"): indigo.activePlugin.indiLOG.log(10, "RequestHandler  do_GET ..  ip{} , path:{}".format(self.client_address, self.path))
			indigo.activePlugin.addtoAnalyzePollerQueue( {"ipNumber":self.client_address[0], "page":"httpAction", "data":{"path": self.path}}  )
		except Exception:
			indigo.activePlugin.indiLOG.log(30, "", exc_info=True)
		return


###################	 HTTP listen section  receive data from shelly devices via HTTP comm  end			 #################
##################################################################################################################
##################################################################################################################




##################################################################################################################
####-----------------  valiable formatter for differnt log levels ---------
# call with:
# formatter = LevelFormatter(fmt='<default log format>', level_fmts={logging.INFO: '<format string for info>'})
# handler.setFormatter(formatter)
class LevelFormatter(logging.Formatter):
	def __init__(self, fmt=None, datefmt=None, level_fmts={}, level_date={}):
		self._level_formatters = {}
		self._level_date_format = {}
		for level, formt in level_fmts.items():
			# Could optionally support level names too
			self._level_formatters[level] = logging.Formatter(fmt=formt, datefmt=level_date[level])
		# self._fmt will be the default format
		super(LevelFormatter, self).__init__(fmt=formt, datefmt=datefmt)

	def format(self, record):
		if record.levelno in self._level_formatters:
			return self._level_formatters[record.levelno].format(record)

		return super(LevelFormatter, self).format(record)




