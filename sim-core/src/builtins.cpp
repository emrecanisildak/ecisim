// Bağlayıcı, statik kitaplıkta kimsenin çağırmadığı nesne dosyasını atar ve REGISTER_* satırları kaybolur.
// Kitaplıkla gelen her tür dosyası bu yüzden buraya bir satır ekler. Kitaplık dışındaki türler için gerekmez.
#include "builtins.h"

namespace simcore {

void LinkFixedWingMotion();
void LinkGroundMotion();
void LinkHelicopterMotion();
void LinkHumanMotion();
void LinkMultirotorMotion();
void LinkPassiveSubsystems();
void LinkDroneSubsystems();

void LinkBuiltIns() {
    LinkFixedWingMotion();
    LinkGroundMotion();
    LinkHelicopterMotion();
    LinkHumanMotion();
    LinkMultirotorMotion();
    LinkPassiveSubsystems();
    LinkDroneSubsystems();
}

}  // namespace simcore
