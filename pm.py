from astropy.io import fits
from astropy.table import Table
from astropy.coordinates import SkyCoord
import astropy.units as u
from astropy.time import Time

cat_path = 'test.cat'
gaia_path = 'GAIA-DR3_0743-1602_r189.cat'

# Открываем исходный FITS-файл, так как нам понадобятся все его HDU для корректного сохранения
hdul = fits.open(gaia_path)

inp  = Table(fits.open(cat_path)[2].data)
gaia = Table(hdul[2].data)

# 1. Задаем эпохи
gaia_epoch = Time(2016.0, format='jyear')
target_epoch = Time('1984-07-15T00:00:00', format='isot', scale='utc') 

# 2. Инициализируем координаты SExtractor
ic = SkyCoord(inp['ALPHA_J2000'], inp['DELTA_J2000'], unit='deg')

# 3. Инициализируем Gaia с учетом собственного движения (PM)
gc_2016 = SkyCoord(
    ra=gaia['X_WORLD'] * u.deg,
    dec=gaia['Y_WORLD'] * u.deg,
    pm_ra_cosdec=gaia['PMALPHA_J2000'] * u.mas / u.yr,
    pm_dec=gaia['PMDELTA_J2000'] * u.mas / u.yr,
    obstime=gaia_epoch
)

# 4. Пересчитываем координаты Gaia на эпоху кадра
gc_target = gc_2016.apply_space_motion(target_epoch)

# 5. Кросс-матчинг
idx, sep, _ = ic.match_to_catalog_sky(gc_target)

# Обновляем координаты в таблице на новые (в градусах)
gaia['X_WORLD'] = gc_target.ra.deg
gaia['Y_WORLD'] = gc_target.dec.deg

# Заменяем данные во втором HDU исходного списка на обновленную таблицу
hdul[2].data = gaia.as_array()

output_gaia_path = gaia_path.replace('.cat', '_epoch_1984.cat')
hdul.writeto(output_gaia_path, overwrite=True)
hdul.close()
