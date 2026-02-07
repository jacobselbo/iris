
# WAKE_DETECTED

On click, or wake word detected.
Signals program to start listening for a command

# COMMAND_CHUNK

When listening for a command, sends this as a chunk of the command to append

# SLEEP_DETECTED

On click, or empty string read in command chunk.
Signals program to stop listening for a command and flush/handle the current one

# TOGGLE_STREAM

Toggle whether or not to listen to the microphone
