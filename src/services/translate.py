from google.cloud import translate_v2 as translate

class TranslateService:
    def __init__(self):
        # Uses GOOGLE_APPLICATION_CREDENTIALS automatically if set in environment
        self.client = translate.Client()

    def translate_text(self, text: str, target_language: str = "en"):
        """
        Translates text to the specified target language.
        """
        result = self.client.translate(text, target_language=target_language)
        return result.get("translatedText")

    def translate_batch(self, texts: list[str], target_language: str = "en") -> list[str]:
        """
        Translates a list of texts to the specified target language.
        """
        if not texts:
            return []
        results = self.client.translate(texts, target_language=target_language)
        # Results can be a single dict (if 1 text passed) or list of dicts.
        if isinstance(results, dict):
            return [results.get("translatedText")]
        return [res.get("translatedText") for res in results]
