# Loukmane Aissaoua Teleport - Android

Works together with the desktop version (same Wi-Fi, same protocol):
UDP 50555 for discovery, TCP 50556 for transfers. `core.py` is the same file
as in the desktop project.

## Get the APK (no Linux needed) - GitHub
1. Create a free GitHub repository and upload everything in this folder
   (including the hidden `.github` folder).
2. Open the repository -> Actions -> "Build APK" -> Run workflow
   (it also runs on every push).
3. After ~20-40 minutes download the artifact "Teleport-APK" and unzip it.
4. Copy the .apk to the phone and install it (allow "install unknown apps").

## Or build it yourself (Ubuntu / WSL)
    sudo apt install -y git zip unzip openjdk-17-jdk autoconf libtool pkg-config \
        zlib1g-dev libncurses5-dev libncursesw5-dev cmake libffi-dev libssl-dev
    pip install buildozer "cython<3"
    buildozer -v android debug      # APK appears in ./bin

## Test on a PC first
    pip install kivy
    python main.py

## Notes
- Keep the app open (screen on) to receive files; Android pauses background apps.
- Received files are saved in Documents/Loukmane Aissaoua Teleport.
- Phone and computers must be on the same Wi-Fi, without "client isolation".
