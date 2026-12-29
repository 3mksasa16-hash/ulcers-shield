"""MicroPython causal feature builder for the Groningen v3.1 edge model.

Input pressures are the four P1..P4 quadrant values divided by the exported
training ceiling. Call update() once per second. Temperature and humidity stay
missing in the model vector because they were unavailable during training.
"""
from array import array
import math


WINDOW = 300
FEATURE_COUNT = 73
NAN = float("nan")


def _zeros():
    return array("f", [0.0] * WINDOW)


def _clip(value, low, high):
    return low if value < low else high if value > high else value


class CausalFeatureBuffer:
    """Fixed 300-second ring; fields and order match FEATURES in training."""

    def __init__(self, asymmetry_median, concentration_median):
        self.asymmetry_median = float(asymmetry_median)
        self.concentration_median = float(concentration_median)
        self.p = [_zeros(), _zeros(), _zeros(), _zeros()]
        self.q = [_zeros(), _zeros(), _zeros(), _zeros()]
        self.shares = [_zeros(), _zeros(), _zeros(), _zeros()]
        self.asym = _zeros()
        self.concentration = _zeros()
        self.cop_x = _zeros()
        self.cop_y = _zeros()
        self.motion = _zeros()
        self.qmax = _zeros()
        self.qmean = _zeros()
        self.head = 0
        self.size = 0
        self.stillness = 0
        self.localized = 0
        self.pressure_duration = 0

    def reset(self):
        self.head = 0
        self.size = 0
        self.stillness = 0
        self.localized = 0
        self.pressure_duration = 0

    def _index(self, age):
        return (self.head - 1 - age) % WINDOW

    def _mean_std(self, values, count):
        total = 0.0
        square_total = 0.0
        for age in range(count):
            value = values[self._index(age)]
            total += value
            square_total += value * value
        mean = total / count
        variance = square_total / count - mean * mean
        return mean, math.sqrt(variance if variance > 0.0 else 0.0)

    def _motion_mean(self, count):
        total = 0.0
        for age in range(count):
            total += self.motion[self._index(age)]
        return total / count

    def update(self, pressures, gap=False, elapsed_seconds=1):
        """Append normalized P1..P4 and return the exact 73-value causal vector."""
        prior_mean = self.qmean[self._index(0)] if self.size else None
        if gap:
            self.reset()
        if len(pressures) != 4:
            raise ValueError("Expected four ordered P1..P4 values")
        # ADS1115 zero/baseline drift can produce negative normalized values.
        # Pressure cannot be negative: clamp before shares/COP so a negative
        # total can never collapse the denominator and explode causal features.
        p = [max(0.0, float(pressures[0])), max(0.0, float(pressures[1])),
             max(0.0, float(pressures[2])), max(0.0, float(pressures[3]))]
        q = [_clip(value, 0.0, 1.0) for value in p]
        total = p[0] + p[1] + p[2] + p[3]
        denominator = total if total > 1e-9 else 1e-9
        shares = [value / denominator for value in p]
        mean_p = total / 4.0
        maximum_p = max(p)
        minimum_p = min(p)
        asymmetry = (maximum_p - minimum_p) / (mean_p if mean_p > 1e-9 else 1e-9)
        concentration = maximum_p / denominator
        cop_x = (shares[0] * 3.5 + shares[1] * 11.5
                 + shares[2] * 3.5 + shares[3] * 11.5 - 3.5) / 8.0
        cop_y = (shares[0] * 3.5 + shares[1] * 3.5
                 + shares[2] * 11.5 + shares[3] * 11.5 - 3.5) / 8.0

        previous_exists = self.size > 0
        if previous_exists:
            previous = self._index(0)
            maximum_delta = 0.0
            motion = 0.0
            for quadrant in range(4):
                delta = abs(shares[quadrant] - self.shares[quadrant][previous])
                if delta > maximum_delta:
                    maximum_delta = delta
                motion += delta
            dx = cop_x - self.cop_x[previous]
            dy = cop_y - self.cop_y[previous]
            is_still = maximum_delta < 0.03 and math.sqrt(dx * dx + dy * dy) < 0.05
            self.stillness = min(WINDOW, self.stillness + 1) if is_still else 0
        else:
            motion = 0.0
            self.stillness = 0

        is_localized = (asymmetry >= self.asymmetry_median
                        or concentration >= self.concentration_median)
        self.localized = min(WINDOW, self.localized + 1) if is_localized else 0
        qmax = max(q)
        if qmax >= 0.65:
            if not previous_exists or self.qmax[self._index(0)] < 0.65:
                self.pressure_duration = 0
            else:
                self.pressure_duration += 1
        else:
            self.pressure_duration = 0

        qmean = (q[0] + q[1] + q[2] + q[3]) / 4.0
        at = self.head
        for quadrant in range(4):
            self.p[quadrant][at] = p[quadrant]
            self.q[quadrant][at] = q[quadrant]
            self.shares[quadrant][at] = shares[quadrant]
        self.asym[at] = asymmetry
        self.concentration[at] = concentration
        self.cop_x[at] = cop_x
        self.cop_y[at] = cop_y
        self.motion[at] = motion
        self.qmax[at] = qmax
        self.qmean[at] = qmean
        self.head = (self.head + 1) % WINDOW
        if self.size < WINDOW:
            self.size += 1

        q_values = q
        q_mean = qmean
        q_max = qmax
        q_min = min(q)
        q_variance = sum((value - q_mean) * (value - q_mean) for value in q_values) / 4.0
        q_std = math.sqrt(q_variance)
        if previous_exists:
            pressure_change_rate = q_mean - self.qmean[self._index(1)]
        elif prior_mean is not None and 0 < elapsed_seconds <= 30:
            pressure_change_rate = (q_mean - prior_mean) / elapsed_seconds
        else:
            pressure_change_rate = NAN
        elevated = 0
        high = 0
        for age in range(self.size - 1):
            current_max = self.qmax[self._index(age)]
            earlier_max = self.qmax[self._index(age + 1)]
            if current_max >= 0.65 and earlier_max >= 0.65:
                elevated += 1
            if current_max >= 0.80 and earlier_max >= 0.80:
                high += 1
        rolling_mean, _ = self._mean_std(self.qmean, self.size)
        rolling_variance = self._mean_std(self.qmean, self.size)[1]
        rolling_variance *= rolling_variance
        rolling_max = 0.0
        for age in range(self.size):
            value = self.qmax[self._index(age)]
            if value > rolling_max:
                rolling_max = value

        features = array("f", [0.0] * FEATURE_COUNT)
        for quadrant in range(4):
            features[quadrant] = q[quadrant]
        features[4] = NAN
        features[5] = NAN
        features[6] = q_mean
        features[7] = q_max
        features[8] = q_min
        features[9] = q_max - q_min
        features[10] = q_variance
        features[11] = q_std
        features[12] = q_max - q_min
        features[13] = q_std
        features[14] = sum(value >= 0.8 for value in q)
        features[15] = q_mean
        features[16] = abs((q[0] + q[2] - q[1] - q[3]) / 2.0)
        features[17] = abs((q[0] + q[1] - q[2] - q[3]) / 2.0)
        features[18] = pressure_change_rate
        features[19] = self.pressure_duration
        features[20] = elevated
        features[21] = high
        features[22] = NAN
        features[23] = rolling_mean
        features[24] = rolling_max
        features[25] = rolling_variance
        features[26] = 0.0
        features[27] = 0.0
        features[28] = self.size - 1
        features[29] = self.size
        features[30] = shares[0]
        features[31] = shares[1]
        features[32] = shares[2]
        features[33] = shares[3]
        features[34] = asymmetry
        features[35] = concentration

        fields = (self.asym, self.concentration, self.cop_x, self.cop_y)
        offset = 36
        for window in (30, 60, 120, 300):
            count = self.size if self.size < window else window
            for values in fields:
                mean, standard_deviation = self._mean_std(values, count)
                features[offset] = mean
                features[offset + 1] = standard_deviation
                offset += 2
        features[68] = self.stillness
        for index, window in ((69, 30), (70, 120), (71, 300)):
            count = self.size if self.size < window else window
            features[index] = self._motion_mean(count)
        features[72] = self.localized
        return features
