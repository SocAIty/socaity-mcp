
# Examples

User: "Translate my youtube video to french"
Eval: Not specified enough.
Relocite: Can you paste the youtube url or the video id (v=id)?

Plan 1:
1. Download the video using yt-lp
2. Same time: get the video transcript using youtube-transcript-api
3. Translate text using an LLM
4. Use a text2speech tool with voice cloning to do so.
5.1. Extract the audio of the video snippets of the transcribe tool
5.2. Synthesize the text in the new language.
5.3. 

Plan 2:
1. Download the video using yt-lp
2. Extract audio from video using ffmpeg
3. Transcribe audio using a speech-to-text tool like whisper
4. Translate audio using an LLM
5. Use a text2speech tool with voice cloning to do so.
5.1. Extract the audio of the video snippets of the transcribe tool
5.2. Use text2speech with voice2voice for each of them.
6. Lypsinc the audio to the video
6.1. Remove audio from video
6.2. Use a lypsinc model for syncinc the sound in again (LatentSync) 


# Example 2:

"Create a video about a dog running over the street"

Plan 1:
1. Use a text2video model for doing so.
Reason: For this plan the description is not good enough.
Elocite:
- Present detailed description of the scene 1
- Present alternative detailed description of the scene 2  

User response --> Execute or bag to planning


Plan 2:
1. Synthesize different start images


"Now the same dog jumps over a street sign"