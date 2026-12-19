# Andaaz Se (अंदाज़ से)

Dadi never measures. She says "बस इतना" and pours. Andaaz Se turns a video of her cooking into a recipe a first-time cook can follow.

- **Every line goes back to her.** Tap an ingredient or step and the video jumps to the second she said it or showed it.
- **Nothing is made up.** Code checks every quote against what she really said and removes the ones it cannot find.
- **What she left unclear goes to Ask Dadi:** a list of what to ask her, in Hindi, next time you are with her.
- **Start cooking:** one step at a time in large type, with the screen kept awake.

## How it works

| Step | What does it | File |
|---|---|---|
| 1. Keep the video | Amazon S3, private bucket | `andaaz/aws.py` |
| 2. Turn her Hindi into words with times | Amazon Transcribe (`hi-IN`) | `andaaz/aws.py` |
| 3. Watch the whole video for when each thing goes in | Gemini | `andaaz/look.py` |
| 4. Look closely where her words are not enough ("थोड़ा सा", "इतना") | Gemini, on a short clip and sharp stills | `andaaz/look.py` |
| 5. Listen again where she says a number | Gemini | `andaaz/look.py` |
| 6. Write the recipe, then read it like a nervous first-time cook and fix it | Two Strands agents | `andaaz/writer.py` |
| 7. Check every quote, number and time; collect the doubts | Plain Python, no AI | `andaaz/recipe.py` |
| 8. Serve the site and run the work | AWS Lambda behind API Gateway | `app.py`, `deploy/` |

Gemini does the watching because Amazon Bedrock was not available on our AWS project. Strands is the AWS open-source agent toolkit, so moving the agents to Bedrock means changing the model class in `writer.py`.

## Files

```
app.py             the site and its API, same code on a laptop and in Lambda
andaaz/
  pipeline.py      the whole run, in order. Start reading here
  aws.py           S3 and Transcribe
  gemini.py        Gemini calls, with the next model stepping in when one is busy
  look.py          finds the vague moments and looks at them closely
  writer.py        the two agents
  recipe.py        the recipe's shape and the checks that keep it honest
  video.py         ffmpeg
web/               the site: one page, one stylesheet, one script
tests/             offline checks, no AWS or Gemini needed
deploy/            container and CloudFormation template
film/              source of the demo film
docs/              plan and first design
```

## Run it on a laptop

Needs Python 3.12, [uv](https://docs.astral.sh/uv/), ffmpeg, an AWS profile and a Gemini API key.

```
uv venv --python 3.12 && uv pip install -r requirements.txt
cp .env.example .env                                    # then fill it in
.venv/bin/python -m tests.test_pipeline                 # offline checks
.venv/bin/python -m andaaz.pipeline video.mp4           # one video, from the terminal
.venv/bin/python app.py                                 # the site, on http://localhost:8000
```

The bucket must allow `POST` from `http://localhost:8000` in its CORS settings for uploads from the browser. A recipe opens at `/#<id>`.

## Privacy

Videos stay in a private bucket and are opened with links that stop working after an hour. Anyone with a recipe's link can open that recipe, so share it only with family. Uploading needs a passcode. Gemini's free tier may use what is sent to it to improve Google's products, so ask before uploading someone's video.

## Limits

- Amounts she only shows are estimates and are written as "about".
- It is built for Hindi speech. Strong dialects and noisy kitchens lose words.
- The free Gemini limit allows only a few videos a day.

## AI tools used

Amazon Transcribe, Google Gemini and Strands Agents run in the product. An AI coding assistant helped write the code. The demo film's kitchen clips, music and narrator were made with Google Gemini.
