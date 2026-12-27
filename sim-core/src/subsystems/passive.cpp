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
REGISTER_SUBSYSTEM("turret", Subsystem);
REGISTER_SUBSYSTEM("helmet", Subsystem);
REGISTER_SUBSYSTEM("vest", Subsystem);
REGISTER_SUBSYSTEM("backpack", Subsystem);
REGISTER_SUBSYSTEM("clothing", Subsystem);
REGISTER_SUBSYSTEM("breathing", Subsystem);
REGISTER_SUBSYSTEM("belt", Subsystem);
REGISTER_SUBSYSTEM("radio", Subsystem);
REGISTER_SUBSYSTEM("harness", Subsystem);
REGISTER_SUBSYSTEM("bag", Subsystem);
REGISTER_SUBSYSTEM("hose", Subsystem);

void LinkPassiveSubsystems() {}

}  // namespace simcore
