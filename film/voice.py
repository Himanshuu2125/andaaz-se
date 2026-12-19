"""Narration with Amazon Polly. Writes public/vo/*.mp3"""
import boto3, pathlib, sys
L = {
 "1": ("en", "Ask any dadi how much ghee goes in."),
 "2": ("hi", "बस, इतना सा।"),
 "3": ("en", "She has never measured it. So nobody else can make it."),
 "4": ("en", "So we built something that listens to her. Watches her hands. And writes it all down."),
 "5": ("en", "Every line takes you back to the moment she said it. Or showed it."),
 "6": ("en", "And when it isn't sure, it doesn't guess. It asks her."),
 "7": ("en", "Her video goes to Amazon S3. Amazon Transcribe turns her Hindi into words, each with its own time."),
 "8": ("en", "Gemini looks closely at the moments that matter. And a Strands agent writes the recipe, checking every quote."),
 "9": ("en", "Her hands. Her words. Her recipe. Now, yours too."),
}
voice = sys.argv[1] if len(sys.argv) > 1 else "Kiara"
p = boto3.Session(profile_name="agent-toolkit", region_name="ap-southeast-2").client("polly")
o = pathlib.Path("public/vo"); o.mkdir(parents=True, exist_ok=True)
for k, (lang, text) in L.items():
    r = p.synthesize_speech(Text=text, VoiceId=voice, Engine="generative", OutputFormat="mp3", SampleRate="24000", LanguageCode={"en": "en-IN", "hi": "hi-IN"}[lang])
    (o / f"{k}.mp3").write_bytes(r["AudioStream"].read())
