"""Explicit language registration, no target-repository plugin execution."""
class ProviderRegistry:
    def __init__(self):
        self._providers = {}
        self._suffixes = {}

    def register(self, provider):
        if provider.language in self._providers:
            raise ValueError(f"Duplicate language: {provider.language}")
        for suffix in provider.suffixes:
            if suffix in self._suffixes:
                raise ValueError(f"Duplicate source suffix: {suffix}")
        self._providers[provider.language] = provider
        for suffix in provider.suffixes:
            self._suffixes[suffix] = provider.language

    @property
    def suffixes(self):
        return frozenset(self._suffixes)

    def extract(self, discovery, cache=None):
        for language, provider in sorted(self._providers.items()):
            files = [f for f in discovery.files if self._suffixes[f.suffix] == language]
            if files:
                yield (cache.extract(provider, files, discovery.projects) if cache else provider.extract(files, discovery.projects))
