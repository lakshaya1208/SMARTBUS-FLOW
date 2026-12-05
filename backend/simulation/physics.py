"""Shared synthetic traffic relationships, used by BOTH the live simulation and the
training-data generators so the models learn the world they are applied to."""
import math

from backend.utils.geo import clip

LEVELS = ["Low", "Moderate", "High"]


def hour_demand(h):
    g = lambda mu, sd: math.exp(-((h - mu) ** 2) / (2 * sd ** 2))
    return clip(0.20 + 0.65 * g(9.0, 1.4) + 0.70 * g(18.0, 1.7) + 0.20 * g(13.0, 2.0), 0, 1)


def historical_index(bias, h):
    return clip(bias + 0.6 * hour_demand(h) - 0.25, 0, 1)


def level_of(c):
    return 0 if c < 0.42 else (1 if c < 0.68 else 2)


def observe_traffic(c, noise_density, noise_speed):
    """Latent congestion c in [0,1] -> noisy sensor-like observations."""
    density = clip(8 + 80 * c + noise_density, 2, 110)
    speed = clip(46 - 40 * c + noise_speed, 5, 52)
    return density, speed


def cruise_speed(traffic_speed):
    return clip(0.85 * traffic_speed + 3, 7, 40)


def dwell_seconds(passengers, noise):
    return clip(12 + 0.6 * passengers + noise, 8, 75)
