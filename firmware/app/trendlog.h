#ifndef _TRENDLOG_H_
#define _TRENDLOG_H_

#include "clicks.h"
#include "trend.h"

/**
 * @brief What the trend (lib/trend) records on this controller, for the
 * Trend page and the strip's sparkline.
 */
enum {
    TREND_P,    // pressure, 0.001 mbar, or TREND_NONE (no reading)
    TREND_SP,   // target in AUTO, 0.001 mbar, or TREND_NONE (not in AUTO)
    TREND_V,    // valve, 0.01 %, or TREND_NONE (not calibrated)
};
_Static_assert(TREND_CH == 3 && TREND_LAST == 1u << TREND_SP, "lib_config.h trend values");

void trend_second(const clicks_state_t *s);       // after each 1 s pressure read

#endif // _TRENDLOG_H_
