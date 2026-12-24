from hypothesis import settings

# Hypothesis makes up input for tests (see rough_maps.py). By default, a try that takes longer than
# 200 milliseconds has failed. That is off here, because it says more about what else the computer
# is doing than about Xpired.
settings.register_profile("xpired", deadline=None)
settings.load_profile("xpired")
