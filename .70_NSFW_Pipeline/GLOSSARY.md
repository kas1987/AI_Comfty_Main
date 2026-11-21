# Checkpoint calibration

Measurements taken from generated stills of one checkpoint, kept apart from persona records and from published body statistics.

## Language

**Checkpoint cohort**:
The weight under test, named by that weight, such as `lusty_q4`.
_Avoid_: persona slug, Q4

**Calibration still**:
A generated image whose identity is the SHA256 of its bytes.
_Avoid_: image_file, gallery still

**Frame index**:
The Comfy save counter in the filename.
_Avoid_: sampler seed

**Sampler seed**:
The RNG value used to generate the still.
_Avoid_: frame index

**One-breast view**:
A side or rear-side still scored as a single breast.
_Avoid_: two_breast, profile

**Upper slope**:
The angle, in degrees from horizontal, of the skin edge above the nipple.
_Avoid_: nipple angle, upper-pole shelf, clinical slope

**Drop**:
The nipple’s position as a fraction of the breast-column height.
_Avoid_: drop ratio, sternal-notch-to-nipple distance, ptosis grade

**Waist-hip ratio**:
Waist divided by hip, and only when both values carry an explicit unit.
_Avoid_: in-frame waist-hip ratio, chest-to-lower, Aurora quadrant

**In-frame waist-hip ratio**:
Waist width divided by hip width, measured in pixels inside one still.
_Avoid_: waist-hip ratio

**Medical prior**:
A distribution copied from a published study, under that study’s measure name, population, and unit.
_Avoid_: cell band, clinical z-score

**Checkpoint correlation**:
An association computed only from one checkpoint’s reliable stills.
_Avoid_: anatomical coupling, anatomically_coupled

**Sample association**:
A checkpoint correlation strong enough to report within that checkpoint’s stills.
_Avoid_: anatomical coupling, anatomically_coupled

**Weak sample association**:
A checkpoint correlation that is supported and small.
_Avoid_: decoupled_drift

**Calibration audit**:
A visual-language reading stored against a calibration still.
_Avoid_: image_observation, gallery observation

**Character profile**:
The `CHARACTER_PROFILE.json` file in the character’s folder.
_Avoid_: projection row, Zelex sheet

**Character cup**:
The cup letter recorded in the character profile.
_Avoid_: cup tier, drop band, upper slope, Zelex proportion, projection cup

**Character body type**:
The body-type label recorded in the character profile.
_Avoid_: body type inferred from a still, Zelex proportion, projection body type

**Abstained**:
The absence of a value. Downstream readers do not treat it as a measurement.
_Avoid_: zero, low confidence

**Ptosis grade**:
Regnault’s ordinal position of the nipple against the inframammary fold and the lowest breast contour.
_Avoid_: cup letter, drop, photo column fraction

**Pole split**:
The share of a breast photograph above the nipple line versus below it. Mallucci and Branford reported 45:55 on 100 editor-selected models.
_Avoid_: drop, upper slope, a mean of unselected women

**Photo column fraction**:
The nipple’s height as a fraction of one skin column. It is a pole split only when that column is the breast mound.
_Avoid_: ptosis grade, 45:55 survey result

**Nipple angle**:
The direction the nipple points, upward from the nipple line. Mallucci and Branford reported about 20 degrees on the same selected models.
_Avoid_: upper slope

**Prompt axis**:
One request in a positive prompt: tissue, cup letter, ptosis landmarks, upper pole, or lower pole. Each axis is confirmed by its own measure.
_Avoid_: a cup word used as a hang amount
