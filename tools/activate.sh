# Source this file from Bash or Zsh to activate the project's tools.
if [ -n "${ZSH_VERSION-}" ]; then
    chip_activation_file="${(%):-%N}"
elif [ -n "${BASH_VERSION-}" ]; then
    chip_activation_file="${BASH_SOURCE[0]}"
else
    printf 'Please source tools/activate.sh from Bash or Zsh.\n' >&2
    return 1
fi
chip_project_root="$(cd "$(dirname "$chip_activation_file")/.." && pwd)"
if [ ! -f "$chip_project_root/.venv/bin/activate" ]; then
    printf 'Python environment missing; run tools/setup_environment.py first.\n' >&2
    return 1
fi
chip_java_prefix="$(brew --prefix openjdk@17)" || return 1
if [ ! -x "$chip_java_prefix/libexec/openjdk.jdk/Contents/Home/bin/java" ]; then
    printf 'OpenJDK 17 is missing; run tools/setup_toolchains.py first.\n' >&2
    return 1
fi
export JAVA_HOME="$chip_java_prefix/libexec/openjdk.jdk/Contents/Home"
chip_make_prefix="$(brew --prefix make)" || return 1
export PATH="$chip_project_root/toolchains/riscv/bin:$chip_project_root/toolchains/host/bin:$chip_project_root/toolchains/oss-cad-suite/bin:$chip_project_root/toolchains/sbt/bin:$chip_make_prefix/libexec/gnubin:$JAVA_HOME/bin:$PATH:$chip_project_root/tools/compat"
# Activate last so the project's Python takes priority over the CAD bundle.
source "$chip_project_root/.venv/bin/activate"
unset chip_activation_file chip_java_prefix chip_make_prefix chip_project_root
