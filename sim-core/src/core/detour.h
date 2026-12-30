// Yerde gidenin, önündeki kayaların çevresinden dolaşacağı kısa yol. Aracın yönünü, en dar dönüşünü ve geri manevrayı hesaba katar.
#pragma once

#include <functional>
#include <vector>

#include "simcore/math.h"

namespace simcore {

struct DetourStep {
    Vec3 at;
    bool back = false;  // buraya geri geri gidilir
};

struct DetourBody {
    double unit = 1;            // m; ızgara aralığı, pencere her yöne 60 aralık
    double turn = 0;            // m, en dar dönüş; 0 olduğu yerde döner (kişi)
    double nose = 0, tail = 0;  // m, konumundan öne ve arkaya
    double speed = 0;           // m/s; hızlı giden hemen geri dönemez
};

// kind: bir noktanın çevresi 0 açık, 1 kayaya yakın, 2 kıl payı, 3 kapalı. Hedefe varılamıyorsa ona en yakın yere gider; ilerleme yoksa boş döner.
std::vector<DetourStep> FindDetour(const Vec3& from, double heading_deg, const Vec3& to, const DetourBody& body, const std::function<int(const Vec3&)>& kind);

}  // namespace simcore
