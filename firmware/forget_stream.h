// Clears the mark "the answer's stream has ended" of ESPHome's voice assistant.
//
// ESPHome keeps the mark when a turn ends in another way than by playing to its
// end, for example when the gateway restarts during an answer. The next answer
// would then be cut at its first gap. ESPHome has no action that clears it, and the
// field is protected in a final class. An explicit template instantiation may name
// it all the same (C++ standard, [temp.spec.general]). An ESPHome upgrade that
// renames the field breaks the build, not the speaker.
#pragma once

#include "esphome/components/voice_assistant/voice_assistant.h"

namespace homespeaker {

using esphome::voice_assistant::VoiceAssistant;

void forget_stream(VoiceAssistant &assistant);

template<bool VoiceAssistant::*Field> struct StreamEnded {
  friend void forget_stream(VoiceAssistant &assistant) { assistant.*Field = false; }
};

template struct StreamEnded<&VoiceAssistant::stream_ended_>;

}  // namespace homespeaker
