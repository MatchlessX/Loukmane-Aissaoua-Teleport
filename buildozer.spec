[app]
title = Loukmane Aissaoua Teleport
package.name = teleport
package.domain = dz.khenchela
source.dir = .
source.include_exts = py,png,jpg
source.exclude_dirs = bin,.buildozer,.github
version = 1.0
requirements = python3,kivy==2.3.0,pyjnius,androidstorage4kivy
orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/assets/icon.png
android.presplash_color = #14161c
android.permissions = INTERNET,ACCESS_WIFI_STATE,ACCESS_NETWORK_STATE,CHANGE_WIFI_MULTICAST_STATE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
