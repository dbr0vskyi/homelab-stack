// Lets the speaker start after it was flashed over USB.
//
// The chip's download mode switches on interrupts of the USB port that ESP-IDF's
// driver neither expects nor clears, and the restart after flashing keeps them on.
// The first one then fires without end and the watchdog restarts the speaker, again
// and again, until its power is cut. This switches them all off before the logger
// starts the driver, which switches on the ones it needs.
#pragma once

#include "hal/usb_serial_jtag_ll.h"

namespace homespeaker {

__attribute__((constructor)) static void quiet_usb() { usb_serial_jtag_ll_disable_intr_mask(UINT32_MAX); }

}  // namespace homespeaker
