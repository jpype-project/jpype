# Conda-Recipe
This recipe follows conda-forge/jpype1-feedstock and should be kept in close sync with it.
By doing so, we ensure that upcoming releases on Conda-Forge can be achieved more easily.

It uses the v1 recipe format (`recipe.yaml`) and is built with
[rattler-build](https://rattler.build), which conda-forge supports as well
(`conda_build_tool: rattler-build` in a feedstock's `conda-forge.yml`).

`variants.yaml` holds the compiler, stdlib and Python versions, copied from
the current conda-forge pinning. CI builds one variant only, the newest Python.

## Prerequisites

    conda install -c conda-forge rattler-build

## Run it
From the repository root:

    rattler-build build --experimental -r project/conda_recipe -c conda-forge

`--experimental` enables `load_from_file()`, which reads the version from `pyproject.toml`.
