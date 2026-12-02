"""Small authenticated quota diagnostic; never logs credentials or user prompts."""
import json
from . import config, llm

def main():
    from google import genai
    from google.genai import types
    if not config.GOOGLE_API_KEY:
        raise RuntimeError('GOOGLE_API_KEY is not configured')
    client=genai.Client(api_key=config.GOOGLE_API_KEY,http_options=types.HttpOptions(timeout=60000))
    passed=0
    for model in llm._gemini_candidates(client)[:8]:
        try:
            response=client.models.generate_content(model=model,contents='Return the JSON object {"ok":true}.',
                config=types.GenerateContentConfig(max_output_tokens=512,response_mime_type='application/json'))
            print(json.dumps({'model':model,'status':'available','has_text':bool(response.text)}),flush=True)
            passed+=1
        except Exception as exc:
            # The only request text is the fixed health check above. Redact the
            # credential defensively, preserving quota IDs and retry information.
            detail=str(exc).replace(config.GOOGLE_API_KEY,'[REDACTED]')
            print(json.dumps({'model':model,'status':llm._status_code(exc),'detail':detail[:5000]}),flush=True)
    return 0 if passed else 1

if __name__=='__main__':raise SystemExit(main())
