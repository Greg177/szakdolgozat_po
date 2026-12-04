import logging
import os
import sysconfig

logger = logging.getLogger(__name__)

CA_BUNDLE_ENV_VARS = ("CURL_CA_BUNDLE", "REQUESTS_CA_BUNDLE")
NVIDIA_DLL_SUBDIRS = (("cublas", "bin"), ("cudnn", "bin"))

_cuda_dll_path_prepared = False


def clear_broken_ca_bundle_vars() -> None:
    for variable in CA_BUNDLE_ENV_VARS:
        value = os.environ.get(variable)
        if value and not os.path.exists(value):
            logger.warning(
                "%s nem letezo fajlra mutat (%s) - figyelmen kivul hagyva.", variable, value
            )
            del os.environ[variable]


def prepare_cuda_dll_path() -> None:
    global _cuda_dll_path_prepared

    if _cuda_dll_path_prepared or os.name != "nt":
        return

    nvidia_base = os.path.join(sysconfig.get_paths()["purelib"], "nvidia")
    dll_dirs = [
        os.path.join(nvidia_base, *parts)
        for parts in NVIDIA_DLL_SUBDIRS
        if os.path.isdir(os.path.join(nvidia_base, *parts))
    ]

    if dll_dirs:
        os.environ["PATH"] = os.pathsep.join(dll_dirs) + os.pathsep + os.environ["PATH"]
        logger.info("CUDA DLL utvonalak a PATH elejere fuzve: %s", dll_dirs)
    else:
        logger.info("nvidia-* pip csomagok nem talalhatok - CUDA DLL utvonal kihagyva.")

    _cuda_dll_path_prepared = True


def prepare_runtime() -> None:
    clear_broken_ca_bundle_vars()
    prepare_cuda_dll_path()