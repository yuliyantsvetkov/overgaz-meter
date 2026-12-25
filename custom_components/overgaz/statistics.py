"""Import monthly consumption into Home Assistant long-term statistics."""

from datetime import datetime

from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import (
    async_add_external_statistics,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import VolumeConverter

from .api import GasUsageData
from .const import DOMAIN


@callback
def async_import_history(
    hass: HomeAssistant, entry: ConfigEntry, data: GasUsageData
) -> None:
    """Add each month's consumption, dated to the month it was used in.

    The portal publishes a month after it has ended, so a sensor would show it
    in the wrong month. External statistics can be back-dated. Every update
    rewrites all months, which also picks up corrections.
    """
    if not data.monthly:
        return

    total = 0.0
    statistics: list[StatisticData] = []
    for year, month, value in data.monthly:
        total += value
        start = datetime(year, month, 1, tzinfo=dt_util.get_default_time_zone())
        statistics.append(StatisticData(start=start, state=value, sum=total))

    metadata = StatisticMetaData(
        mean_type=StatisticMeanType.NONE,
        has_sum=True,
        name="Overgaz gas consumption",
        source=DOMAIN,
        statistic_id=f"{DOMAIN}:gas_consumption_{entry.entry_id.lower()}",
        unit_class=VolumeConverter.UNIT_CLASS,
        unit_of_measurement=UnitOfVolume.CUBIC_METERS,
    )
    async_add_external_statistics(hass, metadata, statistics)
