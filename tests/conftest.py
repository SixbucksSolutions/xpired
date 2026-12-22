from hypothesis import settings

# How long one try takes says more about what else the computer is doing than about Xpired.
settings.register_profile("xpired", deadline=None)
settings.load_profile("xpired")
