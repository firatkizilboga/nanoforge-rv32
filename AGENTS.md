# Project instructions

## Current authorization

The user has authorized repository and development-environment setup, including
fetching upstream sources and preparing dependencies. Environment setup helpers,
dependency manifests, and documentation are in scope.
The user has also authorized generating and building an initial FPGA bitstream
without the physical board. Build configuration and integration fixes are in
scope. OS/application implementation, OS patches, and physical programming are
not yet requested.

## Accepted direction

- NuttX with VexRiscv-SMP, initially one core, integrated using LiteX.
- Prioritize an inspectable networking stack and useful userspace, including
  separately compiled, loadable programs.
- Share one physical UART between console input/output and networking.
- Reuse existing hardware IP. Do not invent custom RTL to create project work.
- The assumed build target is Tang Nano 20K; confirm the physical model before
  loading hardware. The board is not currently available.

## Working conventions

Preserve local changes. Keep upstream source provenance and licenses intact.
Distinguish proposed configuration, source-level support, successful builds,
and tests on physical hardware. Never present one as evidence of another.
