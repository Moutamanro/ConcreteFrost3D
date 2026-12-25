# ConcreteFrost3D

A virtual ASTM C666 freeze–thaw chamber. Put up to 12 concrete cubes of up to four mixes in the rack, choose Procedure A (freezing and thawing in water) or B (freezing in air, thawing in water), run the cycles, and see what happens to each cube: relative dynamic modulus, durability factor, surface scaling, mass loss and strength.

![The chamber after 130 cycles](docs/chamber.png)

## Start

Windows: install Python 3.11 or later (tick "Add python.exe to PATH") and double-click `START_APP.bat`. The first start downloads the packages.

Other systems: `pip install -r requirements.txt`, then `python main.py`.

Without the window: `python main.py examples/air_content.json --out results` writes the results folder described below.

## Saving results

Run a test, then press **Save results** on the Results page (Ctrl+E) and choose where. The app makes a new folder, `<project>_results`, and never overwrites an earlier one:

- `project.json`: every input and the random seed. Open it in the app to repeat the test exactly.
- `summary.csv`: one row per cube after the last cycle, with durability factor and the cycle at which the modulus fell below 60 %.
- `history.csv`: modulus, mass loss and strength of every cube at every stored cycle.
- `temperature.csv`: chamber and cube centre through one cycle, for each mix.
- `laboratory_range.csv`: the range of each mix between laboratories.
- `chart_*.png/.pdf` and `view_*.png`: the charts and the 3D view.

`examples/` holds four saved tests of twelve cubes each: air content in Procedures A and B, air content in 150 mm cubes, and w/c.

## What is calculated

1. **Temperature.** Transient 3D heat flow in an eighth of the cube (5 mm cells), with the latent heat of the pore water. The plant changes over when the cube centre reaches its target, so the cycle length is a result, not an input. It is checked against the C666 limits.
2. **Ice.** Capillary porosity from w/c and hydration (Powers; Hansen 1986; Mills 1966). A pore freezes at the temperature given by its radius (Brun 1977) on a log-normal pore size distribution with a median radius of 20 nm at w/c 0.45 (assumed).
3. **Pore pressure.** Water expelled by the ice flows to the nearest air void (Powers 1949): pressure rises with freezing rate and with the air-void spacing factor (ASTM C457), and falls with permeability. The pressure is averaged over blocks of 5 mm.
4. **Damage.** A cell is damaged in a cycle only where the pressure exceeds its tensile strength:
   `dD/dN = rate · ice · (p/ft − 1)^n · (1 + b·D)`, with D capped at 0.95.
5. **Results.** Modulus of the cube = geometric mean of 1 − D. Strength = modulus^1.1. Scaling depth follows the damage of the surface cells and a random skin strength; its volume is the mass loss.

Air content and strength vary between cubes of one mix (5 % by default) and strength varies inside a cube (15 %). The stone pattern in scaled spots is decoration; the depth of the spots is calculated.

## How good it is

`python validation/verify.py` checks the numerics; the output is in `validation/verification.txt`. The heat solver is within 0.03 °C of the exact series solution at 5 mm cells. Halving the cells changes the modulus after 300 cycles by at most 2.4 points over 24 cases.

The 5 mm averaging length (`LENGTH` in `model.py`) belongs to the fitted model. Without it, finer cells raise the pressure at edges and the modulus changes by up to 27 points for air-entrained concrete. If you change it, fit the coefficients again.

`python validation/calibrate.py` and `python validation/validate.py` reproduce these numbers; the output is in `validation/results.txt`.

| Check | Result |
|---|---|
| Calibration: Xu et al. 2025, w/c 0.45, air 0.8, 2.7, 4.5 and 6.6 % | RMSE 0.8 points of modulus loss, R² 0.99, five fitted parameters |
| Plant: cycle of the same test, 108 min freezing and 70 min thawing | fitted (heat transfer 41 W/m²K, warm setting 17.8 °C) |
| Control mixes of 11 other studies, each predicted without itself | median error 13.5 points, mean error 22 points |
| The same, guessing the median loss of the other studies | median error 18.0 points, mean error 22 points |

The calibration targets are the authors' fitted curves, not raw readings, up to 40 % loss.

**Use the app to compare mixes and conditions. Do not use it to predict the result of a particular laboratory, or for design.** Across laboratories it is only slightly better than a guess. The shaded range on the chart is one standard deviation of the damage rate between the calibration laboratory and the seven laboratories the model can reproduce. The other four are missed (it gives far too little damage): Gao, Arowojolu, Yuan and Cho, all air-entrained. Where a study did not report cement, air or strength, `validate.py` assumes them, which is part of the error.

Choices made after seeing the validation data, so they are not blind: permeability proportional to capillary porosity squared (1 and 3 were also tried), the centre of the damage rate, and damage proportional to freezable water. The last one was added because w/c had almost no effect without it, not because it lowered the error.

Other limits:

- C666 is written for prisms and cylinders. Cubes are an adaptation. Check the cycle limits against the edition you cite.
- Procedure B is checked for direction only: less severe than A, as Karagöl et al. 2018 report. Its size is not validated.
- Mass loss is indicative. Measured mass loss at the same modulus loss differs tenfold between studies.
- Beyond the 60 % limit the curves are extrapolation.
- Not modelled: de-icing salt, frost-susceptible aggregates, supplementary cementitious materials and nano-additives, curing age, water uptake during the test.

To match your own chamber, test one mix, then change **Variation → Damage rate** until the curve fits, and use that value for the other mixes.

## References

- ASTM C666/C666M, Standard Test Method for Resistance of Concrete to Rapid Freezing and Thawing.
- ASTM C457/C457M, Microscopical Determination of Parameters of the Air-Void System in Hardened Concrete.
- Powers TC (1949) The air requirement of frost-resistant concrete. Highway Research Board Proceedings.
- Mills RH (1966) Factors influencing cessation of hydration in water cured cement pastes. Highway Research Board Special Report.
- Brun M et al. (1977) Thermochimica Acta. https://doi.org/10.1016/0040-6031(77)85122-8
- Hansen TC (1986) Materials and Structures. https://doi.org/10.1007/bf02472146
- Karagöl F et al. (2018) Structural Concrete. https://doi.org/10.1002/suco.201700133
- Xu L et al. (2025) Materials 18, 3708. https://doi.org/10.3390/ma18153708
- Validation studies: DOIs in `validation/controls.csv`.

## Files

`frostlab/model.py` physics, `frostlab/coefficients.json` fitted values, `frostlab/scene.py` 3D view, `frostlab/gui.py` window, `frostlab/theme.py` look. Tests: `python tests/test_model.py`.

Licence: GPL-3.0 (`Licence.txt`). The bundled Barlow fonts are under the SIL Open Font License.
