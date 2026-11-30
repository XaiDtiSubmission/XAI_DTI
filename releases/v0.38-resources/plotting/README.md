# Archived R2 plotting source

These source files show how the accepted R2 figures were drawn from saved aggregates. The versioned figure bundle supplies the exact rendered artwork. The original workflows use Python, Matplotlib, NumPy and Pillow, with the font and export environment documented in [runtime.txt](runtime.txt).

- `main_figures.py` uses the original handoff's saved aggregate inputs and the Figure 2/3 verification receipt.
- `supplement_early.py` uses the handoff's exact selected-data members and their figure and data indices.
- `supplement_late.py` verifies R1 ledgers and earlier artwork before the selected R2 redraws.

The source is provided for inspection under the [MIT licence](../../../LICENSE). A faithful rerender requires the exact source data hashes, indices, figure baselines and font configuration expected by the scripts. The evidence ZIP is a public release of saved data. Some public member hashes reflect the existing release transformations documented in the [data manifest](../data_manifest.json).
