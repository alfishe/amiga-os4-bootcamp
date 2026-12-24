# Source this first, in every shell: everything temporary goes to scratch/, nothing to the system disk.
#   . tools/env.sh            (from the root of the repository)
_root=$(git rev-parse --show-toplevel) || return 1
mkdir -p "$_root/scratch/tmp" "$_root/scratch/cache"
export TMPDIR="$_root/scratch/tmp" TMP="$_root/scratch/tmp" TEMP="$_root/scratch/tmp"
export PYTHONPYCACHEPREFIX="$_root/scratch/cache/pycache"
export npm_config_cache="$_root/scratch/cache/npm"
export xcrun_db="$_root/scratch/tmp/xcrun_db"
unset _root
