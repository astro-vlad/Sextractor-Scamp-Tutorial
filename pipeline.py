import subprocess
from multiprocessing import Pool
import json
from pathlib import Path


"""
Пайплайн обработки изображений:

1) определяем небесные координаты -> astrometry (solve-field)
2) извлекаем точки -> sex (SExtractor)
3) отождествляем с каталогом -> scamp
"""


def run_cmd(cmd):
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8"
    )

    for line in iter(process.stdout.readline, ""):
        print(line, end="")

    return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(f"Command failed with exit code {return_code}: {' '.join(cmd)}")


def astrometry(
    fits_path: Path,
    out_dir: Path,
    wcs_path: Path
):
    (out_dir / 'astrometry').mkdir(exist_ok=True)
    cmd = [
        'solve-field', '--invert',
        '--overwrite', '--config',
        'config/astrometry.cfg',
        '--downsample', '2',
        '--dir', str(out_dir),
        '--wcs', str(wcs_path),
        '--no-plots', '--temp-axy',
        '--new-fits', 'none',
        str(fits_path)
    ]

    run_cmd(cmd)


def sex(
    fits_path: Path,
    out_path: Path,
    params,
    config_path: Path = Path('config/default.sex'),
    params_sex=Literal['default'],
    mask_path=None
):
    cmd = [
        'sex',
        str(fits_path),
        '-c',
        str(config_path)
    ]

    cmd += [
        '-PARAMETERS_NAME',
        'config/default.param'
    ]

    cmd += [
        '-CATALOG_NAME',
        str(out_path)
    ]

    cmd += [
        '-XML_NAME',
        str(out_path.with_suffix('.xml'))
    ]

    for p in params:
        cmd += [
            f'-{p}',
            str(params[p])
        ]

    if mask_path:
        cmd += [
            '-WEIGHT_TYPE',
            'MAP_WEIGHT'
        ]
        cmd += [
            '-WEIGHT_IMAGE',
            str(mask_path)
        ]

    run_cmd(cmd)


def scamp(
    cat_path: Path,
    astrometry_res_cat_path: Path,
    out_dir: Path,
    config_path: Path = Path('config/scamp.conf'),
    catalog_name='GAIA-DR3',
    params={},
    load_refcat=None,
    refcat_path=None,
    out_cats=False
):
    cmd = [
        'python3',
        'utils/make_head.py',
        str(astrometry_res_cat_path),
        str(cat_path.with_suffix('.ahead'))
    ]
    run_cmd(cmd)

    cmd = [
        'scamp',
        str(cat_path),
        '-c',
        str(config_path)
    ]

    cmd += [
        '-ASTREF_CATALOG',
        catalog_name
    ]

    cmd += [
        '-CHECKPLOT_NAME',
        ','.join([
            str(out_dir / i)
            for i in
            'fgroups,distort,astr_interror2d,astr_interror1d,astr_referror2d,astr_referror1d,astr_chi2'.split(',')
        ])
    ]

    cmd += [
        '-XML_NAME',
        str(out_dir / 'scamp.xml')
    ]

    cmd += [
        '-CENTROID_KEYS',
        'XWIN_IMAGE,YWIN_IMAGE'
    ]

    cmd += [
        '-DISTORT_KEYS',
        'XWIN_IMAGE,YWIN_IMAGE'
    ]

    cmd += [
        '-CENTROIDERR_KEYS',
        'ERRAWIN_IMAGE,ERRBWIN_IMAGE,ERRTHETAWIN_IMAGE'
    ]

    for p in params:
        cmd += [
            f'-{p}',
            str(params[p])
        ]

    if load_refcat:
        cmd += [
            '-ASTREFCAT_NAME',
            str(load_refcat)
        ]

    if refcat_path:
        cmd += [
            '-REFOUT_CATPATH',
            str(refcat_path)
        ]

    if out_cats:
        cmd += [
            '-MERGEDOUTCAT_NAME',
            str(out_dir / 'merged.cat')
        ]

        cmd += [
            '-FULLOUTCAT_NAME',
            str(out_dir / 'full.cat')
        ]

    run_cmd(cmd)


def _run(
    best_params,
    fits_path,
    workdir
):
    fits_path = Path(fits_path)
    workdir = Path(workdir)
    print('START', fits_path.stem)

    astrometry_dir = workdir / 'astrometry'
    sex_dir = workdir / 'sex'
    scamp_dir = workdir / 'scamp'

    astrometry_dir.mkdir(exist_ok=True)
    sex_dir.mkdir(exist_ok=True)
    scamp_dir.mkdir(exist_ok=True)

    wcs_path = astrometry_dir / f'{fits_path.stem}.wcs'

    mask_path = fits_path.with_name(
        fits_path.name.replace('result', 'mask')
    )

    astrometry(
        fits_path=fits_path,
        out_dir=astrometry_dir,
        wcs_path=wcs_path
    )
    print('ASTROMETRY DONE', fits_path.stem)

    sex(
        fits_path=fits_path,
        params_sex='default',
        out_path=sex_dir / 'res.cat',
        mask_path=mask_path,
        params=best_params['sex']
    )
    print('SEX DONE', fits_path.stem)

    scamp(
        cat_path=sex_dir / 'res.cat',
        astrometry_res_cat_path=wcs_path,
        out_dir=scamp_dir,
        catalog_name='GAIA-DR3',
        params=best_params['scamp'],
        out_cats=True
    )
    print('SCAMP DONE', fits_path.stem)
    print('END', fits_path.stem)


def main_parallel(
    data_dir: Path,
    out_dir: Path
):
    with open('config/best_params.json', 'r') as f:
        best_params = json.load(f)

    args = []

    for fits_path in data_dir.glob('*'):
        workdir = out_dir / fits_path.stem
        workdir.mkdir(exist_ok=True)

        args.append({
            'best_params': best_params,
            'fits_path': str(fits_path),
            'workdir': str(workdir)
        })

    with Pool(processes=8) as pool:
        async_results = [
            pool.apply_async(_run, kwds=arg)
            for arg in args
        ]
        results = [r.get() for r in async_results]




if __name__ == '__main__':
    main_parallel(
        data_dir=Path('data/pics'),
        out_dir=Path('pipelines')
    )
