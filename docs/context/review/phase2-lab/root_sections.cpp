// Integrate two cuts in the same increasing dry-column coordinate.
// Match Slice.bottom including repeated knots and the exact operation order.
#include <cstdint>
#include <cmath>

extern "C" int cuts(int rows, int columns, int count,
                    const double* dp, const double* dm, const double* q, const double* prefix,
                    const std::int64_t* indices, const double* low, const double* high,
                    double* left, double* right) {
    for (int k = 0; k < count; ++k) {
        const auto i = indices[k];
        if (i < 0 || i >= columns) return 1;
        if (!(0. <= low[k] && low[k] <= high[k] &&
              high[k] <= dp[(rows-1)*columns+i]+1.e-9)) return 2;
        auto j = i;
        const auto last = (rows-2)*columns+i;
        auto below = [&](double y) {
            while (j < last && dp[j+columns] < y) j += columns;
            const double remainder = y - dp[j];
            const double f = dm[j] > 0. ? remainder / dm[j] : 0.;
            return prefix[j] + remainder * (q[j] + .5 * f * (q[j+columns]-q[j]));
        };
        left[k] = below(low[k]);
        right[k] = below(high[k]);
        if (!std::isfinite(left[k]) || !std::isfinite(right[k])) return 3;
    }
    return 0;
}
