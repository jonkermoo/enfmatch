# enfmatch

Estimate when an audio or video recording was made by matching the faint mains hum inside it against the power grid's logged frequency.

> **Status:** early development. Nothing works yet. Great Britain first.

## How it works

The grid runs at a nominal 50 Hz (60 Hz in the US), but the real frequency wanders by a few hundredths of a hertz as supply and demand shift. Every generator on one grid is synchronized, so that wander is the same everywhere on the grid at the same moment. Recordings made near mains power pick up a faint copy of it. This technique is called **Electric Network Frequency (ENF) analysis**.

enfmatch extracts that frequency curve from a recording and slides it along the grid operator's public frequency log. The best-fitting position is the likely recording time. When no position fits clearly better than the rest, it reports **no confident match** instead of guessing.

## What it can and cannot tell you

- Can: estimate recording time, check a claimed date, flag splices (the curve jumps at a cut), tell 50 Hz grids from 60 Hz grids.
- Cannot: locate a recording precisely within a grid. Short clips (under a few minutes) are usually ambiguous.
- Absent hum proves nothing on its own: many phones and platforms filter it out.

## Data

Great Britain reference: [NESO system frequency data](https://www.neso.energy/data-portal/system-frequency-data), 1-second resolution, under the NESO Open Data Licence. Reference data and media clips are not committed to this repo.

## Prior work

This builds on, and is checked against, existing work: the Metropolitan Police forensic lab's ENF casework; Robert Heaton's [enf-matching](https://github.com/robert/enf-matching); [Hum Catcher](https://pypi.org/project/hum-catcher/); [Libhum](https://github.com/RaphaelJ/libhum); the Bellingcat community's [ENFormant](https://github.com/CargoCultScientist/ENFormant); and published ENF research.

## License

MIT
