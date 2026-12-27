#pragma once

#include <nlohmann/json.hpp>

namespace simcore {
// Alan sırası korunur: hata iletileri ve denetim aracı dosyadaki sırayı izler.
using Json = nlohmann::ordered_json;
}  // namespace simcore
