"""Explicit resolver registry. No plugin code is loaded from analysed repositories."""
class ResolverRegistry:
    def __init__(self):
        self._passes = {}

    def register(self, language, resolver):
        if language in self._passes:
            raise ValueError(f"Duplicate resolver: {language}")
        self._passes[language] = resolver

    def resolve(self, language, context):
        if language not in self._passes:
            raise ValueError(f"No resolver registered for {language}")
        return self._passes[language](context)
