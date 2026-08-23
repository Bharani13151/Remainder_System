import base64

class VaultService:
    """
    Simulates a secure tokenization vault.
    In a real system, this would be a separate microservice (e.g. HashiCorp Vault)
    that ensures PII is never stored in the clear in the main database.
    """
    
    @staticmethod
    def tokenize(real_value: str) -> str:
        """
        Convert a real phone number/email into an obfuscated token.
        """
        if not real_value:
            return ""
        # Simple mock tokenization (base64 encode with a prefix)
        encoded = base64.b64encode(real_value.encode('utf-8')).decode('utf-8')
        return f"tok_{encoded}"

    @staticmethod
    def detokenize(token: str) -> str:
        """
        Retrieve the real phone number/email from the token.
        """
        if not token or not token.startswith("tok_"):
            # If it's not a token, assume it's already a real value (for backwards compatibility with our raw import)
            return token
            
        encoded = token[4:]
        try:
            return base64.b64decode(encoded.encode('utf-8')).decode('utf-8')
        except Exception:
            return token
