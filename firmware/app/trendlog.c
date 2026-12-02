#include "valve.h"
#include "trendlog.h"

void trend_second(const clicks_state_t *s)
{
    trend_pt_t q;
    bool ok = s->pm_found && s->reading_ok && !s->boost_tripped;
    q.ch[TREND_P] = ok ? s->p_mmbar : TREND_NONE;
    int32_t sp;
    q.ch[TREND_SP] = valve_auto() && valve_target(&sp) ? sp : TREND_NONE;   // the target, in AUTO only
    if (valve_calibrated() && valve_mode() != VALVE_CALIBRATING) {
        int32_t v = (valve_pct_milli() + 5) / 10;
        q.ch[TREND_V] = v < 0 ? 0 : v > 10000 ? 10000 : v;
    } else {
        q.ch[TREND_V] = TREND_NONE;
    }
    trend_add(&q);
}
