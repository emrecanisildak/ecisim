// Bağlayıcı, statik kitaplıkta kimsenin çağırmadığı nesne dosyasını atar ve REGISTER_* satırları kaybolur.
// Kitaplıkla gelen her tür dosyası bu yüzden buraya bir satır ekler. Kitaplık dışındaki türler için gerekmez.
#include "builtins.h"

namespace simcore {

void LinkFixedWingMotion();
void LinkGroundMotion();
void LinkHelicopterMotion();
void LinkPassiveSubsystems();

void LinkBuiltIns() {
    LinkFixedWingMotion();
    LinkGroundMotion();
    LinkHelicopterMotion();
    LinkPassiveSubsystems();
}

}  // namespace simcore
