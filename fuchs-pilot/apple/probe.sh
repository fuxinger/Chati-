#!/usr/bin/env bash
set -euo pipefail
out="$RUNNER_TEMP/fuchs-apple-evidence"
mkdir -p "$out"
cd fuchs-pilot/apple
xcodebuild -version > "$out/xcode.txt"
xcrun simctl list devices available -j > "$out/devices.json"
swift --version > "$out/swift.txt"
sdk="$(xcrun --sdk iphonesimulator --show-sdk-path)"
arch="$(uname -m)"
app="$RUNNER_TEMP/SyntheticProbe.app"
mkdir -p "$app"
xcrun --sdk iphonesimulator swiftc -parse-as-library -sdk "$sdk" -target "$arch-apple-ios17.0-simulator" Probe.swift -o "$app/SyntheticProbe"
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>SyntheticProbe</string>
<key>CFBundleIdentifier</key><string>org.fuchs.syntheticprobe</string>
<key>CFBundleName</key><string>SyntheticProbe</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>MinimumOSVersion</key><string>17.0</string>
<key>LSRequiresIPhoneOS</key><true/>
<key>UIDeviceFamily</key><array><integer>1</integer></array>
<key>UILaunchScreen</key><dict/>
</dict></plist>
PLIST
codesign --force --sign - "$app"
printf 'synthetic simulator compile PASS\n' | tee "$out/build.txt"
device=$(python3 - "$out/devices.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))["devices"]
matches=[x for k,v in d.items() if "iOS" in k for x in v if x.get("isAvailable") and x["name"].startswith("iPhone")]
if not matches: raise SystemExit("No available iPhone simulator")
print(matches[-1]["udid"])
PY
)
echo "$device" > "$out/device.txt"
trap 'xcrun simctl shutdown "$device" || true' EXIT
xcrun simctl boot "$device" || true
xcrun simctl bootstatus "$device" -b
xcrun simctl install "$device" "$app"
xcrun simctl launch "$device" org.fuchs.syntheticprobe | tee "$out/launch.txt"
xcrun simctl io "$device" screenshot "$out/simulator.png"
printf 'synthetic launch completed; not Albumist or UI interaction test\n' > "$out/scope.txt"
