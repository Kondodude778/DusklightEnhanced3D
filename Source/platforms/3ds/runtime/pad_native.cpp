#include "gpu_canary.hpp"
#include "pad_mapping.hpp"
#ifdef DUSK_GAME_STARTUP
#include "application_dump_ctru.hpp"
#include "dev_console.hpp"
#endif
#include "developer_script.hpp"
#include <algorithm>
#include <cmath>
#include <dolphin/os.h>
#include <3ds/types.h>
#include <3ds/result.h>
extern "C" {
#include <3ds/services/hid.h>
#include <3ds/services/irrst.h>
}

#ifdef DUSK_GAME_STARTUP
namespace dusk::native { bool nativeGyroWeaponAimActive(); }
namespace dusk::native {
static float gyroYawRadians, gyroPitchRadians;
bool consumeNativeGyroAim(float& yaw, float& pitch) {
    yaw = gyroYawRadians; pitch = gyroPitchRadians;
    gyroYawRadians = gyroPitchRadians = 0.0f;
    return yaw != 0.0f || pitch != 0.0f;
}
}

static void applyGyroAim(u32& keys, circlePosition& circle, circlePosition& cstick) {
    static bool sensorEnabled = false;
    static bool attempted = false;
    static float degreesPerUnit = 0.0f;
    static float smoothX = 0.0f, smoothY = 0.0f;
    if (!(keys & KEY_ZL)) {
        if (sensorEnabled) HIDUSER_DisableGyroscope();
        sensorEnabled = attempted = false;
        smoothX = smoothY = 0.0f;
        dusk::native::gyroYawRadians = dusk::native::gyroPitchRadians = 0.0f;
        return;
    }
    keys &= ~KEY_ZL; // Preserve ZR as the original GameCube Z button.
    if (!attempted) {
        attempted = true;
        sensorEnabled = R_SUCCEEDED(HIDUSER_EnableGyroscope());
        OSReport("Native ZL gyro enable=%d\n", int(sensorEnabled));
        if (sensorEnabled &&
            R_FAILED(HIDUSER_GetGyroscopeRawToDpsCoefficient(&degreesPerUnit))) {
            degreesPerUnit = 1.0f / 14.0f;
        }
    }
    if (!sensorEnabled) return;
    if (!std::isfinite(degreesPerUnit) || degreesPerUnit <= 0.0f)
        degreesPerUnit = 1.0f / 14.0f;
    angularRate rate{};
    hidGyroRead(&rate);
    smoothX += (rate.z - smoothX) * 0.28f;
    smoothY += (rate.y - smoothY) * 0.28f;
    const auto withRate = [&](s16 stick, float raw) {
        const float velocity = raw * degreesPerUnit;
        // Gentle OoT 3D-style response. At 30 Hz, about 45 degrees/second
        // yields a half-strength virtual stick; small hand tremors are ignored.
        if (std::abs(velocity) < 1.5f) return stick;
        return s16(std::clamp(float(stick) - velocity * (78.0f / 45.0f), -156.0f, 156.0f));
    };
    if (dusk::native::nativeGyroWeaponAimActive()) {
        constexpr float radiansPerDegree = 0.01745329252f;
        dusk::native::gyroYawRadians = -smoothX * degreesPerUnit * radiansPerDegree / 30.0f;
        dusk::native::gyroPitchRadians = -smoothY * degreesPerUnit * radiansPerDegree / 30.0f;
        dusk::native::gyroYawRadians = std::clamp(dusk::native::gyroYawRadians, -0.025f, 0.025f);
        dusk::native::gyroPitchRadians = std::clamp(dusk::native::gyroPitchRadians, -0.025f, 0.025f);
    } else {
        // The C-Stick drives the game's free-look camera. Cap the input so
        // ZL provides a small look adjustment rather than a full turn.
        cstick.dx = s16(std::clamp<int>(withRate(0, smoothX), -48, 48));
        cstick.dy = s16(std::clamp<int>(withRate(0, smoothY), -48, 48));
    }
}
#endif

namespace {
using namespace dusk::native;
static_assert(nativeA == KEY_A && nativeB == KEY_B && nativeStart == KEY_START);
static_assert(nativeX == KEY_X && nativeY == KEY_Y);
static_assert(nativeRight == KEY_DRIGHT && nativeLeft == KEY_DLEFT);
static_assert(nativeUp == KEY_DUP && nativeDown == KEY_DDOWN);
static_assert(nativeL == KEY_L && nativeR == KEY_R);
static_assert(nativeZL == KEY_ZL && nativeZR == KEY_ZR);
bool initialized;
}

// libctru application startup owns HID/IRRST initialization and shutdown.
// The application's once-per-tick hidScanInput also scans IRRST. PADRead uses
// that snapshot; it must not scan twice and consume application key edges.
extern "C" BOOL PADInit() {
    initialized = hidSharedMem != nullptr && irrstSharedMem != nullptr;
    return initialized;
}
extern "C" u32 PADRead(PADStatus* status) {
    if (!status) return 0;
    for (unsigned port = 0; port < PAD_CHANMAX; ++port) {
        status[port] = {};
        status[port].err = PAD_ERR_NO_CONTROLLER;
    }
    if (!initialized || !hidSharedMem || !irrstSharedMem) return 0;
    circlePosition circle{}, cstick{};
    hidCircleRead(&circle);
    irrstCstickRead(&cstick);
    u32 keys = hidKeysHeld();
    dusk::native::applyScriptedInput(keys, circle.dx, circle.dy);
#ifdef DUSK_GAME_STARTUP
    // After a restart of the console GPU guard: pass the warnings and logos.
    if(dusk::native::gpuCanaryPressA())keys|=KEY_A;
#endif
#ifdef DUSK_GAME_STARTUP
    if(dusk::native::applicationDumpInputSuppressed()){
        keys=0;circle={};cstick={};
    }
    // The developer console or its automatic test owns the pad: the game
    // receives only the test's scripted input.
    if(dusk::native::devConsoleOwnsPad())
        dusk::native::devConsoleVirtualPad(keys,circle.dx,circle.dy,cstick.dx,cstick.dy);
    applyGyroAim(keys, circle, cstick);
#endif
    status[0] = dusk::native::mapNativePad(
        {keys, circle.dx, circle.dy, cstick.dx, cstick.dy});
    return 0; // No hardware rumble on New3DS.
}
extern "C" BOOL PADReset(u32) { return initialized; }
extern "C" BOOL PADRecalibrate(u32) { return initialized; }
extern "C" void PADSetSpec(u32) {}
extern "C" void PADSetAnalogMode(u32) {}
extern "C" void PADControlMotor(u32, u32) {} // Device has no rumble motor.
extern "C" void PADControlAllMotors(const u32*) {}
extern "C" BOOL OSGetResetSwitchState() { return false; } // No console reset switch.
