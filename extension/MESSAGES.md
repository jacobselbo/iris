
# WAKE_DETECTED

On click, or wake word detected.
Signals program to start listening for a command

# COMMAND_CHUNK

When listening for a command, sends this as a chunk of the command to append

# CHUNK_RECEIVED

Content script confirms the chunk has been recieved. If this isn't recieved, die.

# KILL

Sleep detected but dont send the command

# CMD_PROCESS

On click, or empty string read in command chunk.
Signals program to stop listening for a command and flush/handle the current one

# TOGGLE_STREAM

Toggle whether or not to listen to the microphone

# GET_CONFIG
Sends a request for the config with a callback provided taking a response, the response
will contain { config } and will return the config js file.
