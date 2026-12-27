// Davranışsız ekipman türleri: kütle, sürükleme, güç ve açma-kapama tabandan gelir, tür başına bir satır yeter.
#include "simcore/subsystem.h"

namespace simcore {

REGISTER_SUBSYSTEM("cargo", Subsystem);
REGISTER_SUBSYSTEM("sign", Subsystem);
REGISTER_SUBSYSTEM("radar", Subsystem);
REGISTER_SUBSYSTEM("avionics", Subsystem);
REGISTER_SUBSYSTEM("pod", Subsystem);
REGISTER_SUBSYSTEM("tank", Subsystem);
REGISTER_SUBSYSTEM("store", Subsystem);
REGISTER_SUBSYSTEM("camera", Subsystem);
REGISTER_SUBSYSTEM("turret", Subsystem);

void LinkPassiveSubsystems() {}

}  // namespace simcore
