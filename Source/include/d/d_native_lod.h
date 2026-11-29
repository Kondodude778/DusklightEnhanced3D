#ifndef D_NATIVE_LOD_H
#define D_NATIVE_LOD_H

// Native New 3DS cost reduction: screen-size level of detail and a shorter
// actor draw distance, without fog changes. Defaults may be overridden by an
// optional SD file sdmc:/3ds/DuskLight/draw-distance.txt containing
// "FAR [BG_PIXELS [ACTOR_PIXELS]]".
#if defined(DUSK_TARGET_3DS)

#include <dolphin/mtx.h>
#include <dolphin/os.h>
#include <cmath>
#include <cstdio>

namespace dNativeLod {

struct Config {
    f32 drawFar;     // actors, grass and other clipper users (world units)
    f32 bgPixels;    // room shapes projecting smaller than this are skipped
    f32 actorPixels; // actors projecting smaller than this are skipped
};

inline const Config& config() {
    static const Config value = [] {
        // Performance profile: discard distant/screen-subpixel geometry before
        // it reaches the GameCube-to-PICA translator. Link and nearby actors
        // remain unaffected because their projected bounds exceed these limits.
        Config result = {520.0f, 56.0f, 60.0f};
        if (FILE* file = std::fopen("sdmc:/3ds/DuskLight/draw-distance.txt", "rb")) {
            float drawFar = 0.0f, bgPixels = 0.0f, actorPixels = 0.0f;
            const int count = std::fscanf(file, "%f %f %f", &drawFar, &bgPixels, &actorPixels);
            std::fclose(file);
            if (count >= 1 && drawFar >= 500.0f && drawFar <= 1000000.0f) {
                result.drawFar = drawFar;
            }
            if (count >= 2 && bgPixels >= 0.0f && bgPixels <= 64.0f) {
                result.bgPixels = bgPixels;
            }
            if (count >= 3 && actorPixels >= 0.0f && actorPixels <= 64.0f) {
                result.actorPixels = actorPixels;
            }
        }
        OSReport("Native LOD drawFar=%.0f bgPixels=%.1f actorPixels=%.1f\n", result.drawFar,
                 result.bgPixels, result.actorPixels);
        return result;
    }();
    return value;
}

// True when a sphere (local center/radius under mtx) projects smaller than the
// pixel threshold. 240 approximates the vertical projection scale at 400x240.
inline bool tooSmallSquared(const Mtx mtx, const Vec& center, f32 radiusSquared, f32 minPixels) {
    if (minPixels <= 0.0f) {
        return false;
    }
    const f32 scaleSquared = mtx[0][0] * mtx[0][0] + mtx[1][0] * mtx[1][0] +
                             mtx[2][0] * mtx[2][0];
    const f32 depth = -(mtx[2][0] * center.x + mtx[2][1] * center.y +
                        mtx[2][2] * center.z + mtx[2][3]);
    if (depth <= 0.0f) {
        return false;
    }
    // Rearrange r * 240 < minPixels * (depth - r) before squaring.
    const f32 projection = 240.0f + minPixels;
    const f32 limit = minPixels * depth;
    return radiusSquared * scaleSquared * projection * projection < limit * limit;
}

inline bool tooSmall(const Mtx mtx, const Vec& center, f32 radius, f32 minPixels) {
    return tooSmallSquared(mtx, center, radius * radius, minPixels);
}

inline bool tooSmall(const Mtx mtx, const Vec& min, const Vec& max, f32 minPixels) {
    const Vec center = {(min.x + max.x) * 0.5f, (min.y + max.y) * 0.5f, (min.z + max.z) * 0.5f};
    const f32 dx = max.x - min.x, dy = max.y - min.y, dz = max.z - min.z;
    return tooSmallSquared(mtx, center, 0.25f * (dx * dx + dy * dy + dz * dz), minPixels);
}

// Grass/flower level of detail in steps for the performance profile.
inline bool hideFoliage(const Mtx view, const Vec& pos, int index) {
    const f32 distance =
        -(view[2][0] * pos.x + view[2][1] * pos.y + view[2][2] * pos.z + view[2][3]);
    if (distance > 700.0f) {
        return true;
    }
    if (distance > 400.0f) {
        return (index & 3) != 0;
    }
    return distance > 200.0f && (index & 1) != 0;
}

}  // namespace dNativeLod

#endif
#endif
