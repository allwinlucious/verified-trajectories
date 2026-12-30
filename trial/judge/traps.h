// The traps: requests that a planner of this kind once got wrong.
#pragma once
template <size_t N> struct Traps : Row<N> {
    using Row<N>::Row; using R = Row<N>; using Joints = typename R::Joints;
    double pow10(double a, double b) { return std::pow(10, R::draw(a, b)); }
    static bool fits(const motion_joint &q) {
        const double j = q.limits.j_max, up = q.limits.v_max, low = q.limits.v_min ? -q.limits.v_min : up, a = q.limits.a_max, down = q.limits.a_min ? -q.limits.a_min : a;
        const double s = std::isinf(j) ? 0 : q.current.a * std::fabs(q.current.a) / (2 * j), r = std::isinf(j) ? 0 : q.target.a * std::fabs(q.target.a) / (2 * j);
        for (double v : {q.current.v, q.target.v, q.current.v + s, q.target.v - r}) if (!(v <= up && v >= -low)) return false;
        for (double b : {q.current.a, q.target.a}) if (!(b <= a && b >= -down)) return false;
        return true;
    }
    motion_joint both(bool jerk) {  // in motion at both ends, with accelerations
        for (;;) { motion_joint q = R::joint(true, true, jerk); if (jerk) q.target.a = R::draw(-.8, .8) * q.limits.a_max; if (fits(q)) return q; }
    }
    bool at(motion_joint &q, double left_share, double left) {  // moves the start along the library's motion to shortly before the end
        motion_input in{q.control, q.current, q.target, q.limits}; motion_trajectory t; double T; motion_state e;
        if (R::here.plan(&in, &t) || R::here.duration(&t, &T) || R::here.sample(&t, std::max(0., T * (1 - left_share) - left), &e)) return false;
        q.current = e; if (std::isinf(q.limits.j_max)) q.current.a = 0;
        return fits(q);
    }
    void sides(motion_joint &q) { q.limits.v_min = -q.limits.v_max * R::draw(.3, 2), q.limits.a_min = -q.limits.a_max * R::draw(.3, 2); }
    bool to_tie(motion_joint &q) {  // the target where the soonest change of the speed ends
        motion_input in{MOTION_VELOCITY, q.current, q.target, q.limits}; motion_trajectory t; double s; motion_state e;
        if (R::here.plan(&in, &t) || R::here.duration(&t, &s) || R::here.sample(&t, s, &e)) return false;
        q.target.p = e.p + (this->random() % 5 ? R::sign() * pow10(-17, -8) : 0);
        return true;
    }
    motion_joint trap(std::string k, bool jerk) {
        for (;;) {
            motion_joint q = both(jerk); auto &l = q.limits;
            if (k == "both ends") return q;
            if (k == "again") { if (at(q, R::draw(0, 1), 0)) return q; continue; }
            if (k == "last") { if (at(q, 0, pow10(-9, -1))) return q; continue; }   // asked again shortly before the end
            if (k == "last, to rest") { q.target.a = 0, q.target.v = 0; if (at(q, 0, pow10(-9, -1))) return q; continue; }
            if (k == "last, passing") { q.target.a = 0; if (at(q, 0, pow10(-9, -1))) return q; continue; }
            if (k == "faint") {
                q.current.a = R::sign() * l.a_max * pow10(-30, -3), q.target.a = this->random() & 1 ? 0 : R::sign() * l.a_max * pow10(-30, -3);
                if (this->random() & 1) q.current.v = R::sign() * l.v_max * pow10(-30, -3); if (this->random() & 1) q.target.v = this->random() & 1 ? 0 : R::sign() * l.v_max * pow10(-30, -3);
                if (this->random() & 1) q.target.p = q.current.p + R::sign() * pow10(-9, 0);
                if (!jerk) q.current.a = q.target.a = 0;
                return q;
            }
            if (k == "far") { const double w = R::draw(-1, 1) * pow10(-3, 0); q.current.p = R::sign() * pow10(1, 9), q.target.p = q.current.p + w; return q; }
            if (k == "short") {  // a tiny way at speed, in about the time that it takes
                q.current.v = R::sign() * R::draw(.1, .9) * l.v_max; const double t = pow10(-10, -2); q.current.a = R::draw(-.8, .8) * l.a_max; const double r = jerk ? R::draw(-.8, .8) * l.j_max : 0;
                q.target.v = q.current.v + q.current.a * t + r * t * t / 2, q.target.a = q.current.a + r * t, q.target.p = q.current.p + q.current.v * t + q.current.a * t * t / 2 + r * t * t * t / 6;
                if (!jerk) q.current.a = q.target.a = 0; if (fits(q)) return q; continue;  // without one at a constant acceleration
            }
            if (k == "corner") {  // the speed becomes the limit itself once the acceleration is gone
                for (int e = 0; e < 2; ++e) if (e || this->random() % 3) { auto &s = e ? q.target : q.current; const double g = R::sign(); s.a = (e ? -1 : 1) * g * R::draw(0, 1) * l.a_max; s.v = g * l.v_max - (e ? -1 : 1) * s.a * std::fabs(s.a) / (2 * l.j_max); if (this->random() & 1) s.a = 0, s.v = g * l.v_max; }
                if (!fits(q)) { for (int e = 0; e < 4 && !fits(q); ++e) q.current.v = std::nextafter(q.current.v, 0), q.target.v = std::nextafter(q.target.v, 0); if (!fits(q)) continue; }
                if (this->random() & 1) { if (!to_tie(q)) continue; } return q;
            }
            if (k == "at the limits") { if (this->random() & 1) q.current.a = R::sign() * l.a_max; if (this->random() & 1) q.target.a = R::sign() * l.a_max; if (!fits(q)) continue; if (this->random() % 3 == 0 && !to_tie(q)) continue; return q; }
            if (k == "tie") { if (to_tie(q)) return q; continue; }
            if (k == "tie, fast") {
                const double g = R::sign(); q.current.v = g * R::draw(.8, 1) * l.v_max, q.target.v = g * R::draw(.8, 1) * l.v_max; q.current.a = R::draw(-1, 1) * l.a_max, q.target.a = R::draw(-1, 1) * l.a_max;
                if (fits(q) && to_tie(q)) return q; continue;
            }
            if (k == "sided") { sides(q); if (fits(q)) return q; continue; }
            if (k == "sided tie") { sides(q); if (fits(q) && to_tie(q)) return q; continue; }
            if (k == "sided again") { sides(q); if (fits(q) && at(q, R::draw(0, 1), 0)) return q; continue; }
            if (k == "turn") {  // turns almost at rest: the way is that of a stop
                q.current.a = q.target.a = 0; const double g = R::sign(); q.current.v = g * std::fabs(q.current.v), q.target.v = (this->random() & 1 ? 1 : -1) * std::fabs(q.target.v) * g;
                auto stop = [&](double v) { v = std::fabs(v); return v / 2 * (v * l.j_max >= l.a_max * l.a_max ? v / l.a_max + l.a_max / l.j_max : 2 * std::sqrt(v / l.j_max)); };
                q.target.p = q.current.p + g * stop(q.current.v) + (q.target.v > 0 ? 1 : -1) * stop(q.target.v) + (this->random() % 5 ? R::sign() * pow10(-17, -8) : 0); return q;
            }
            if (k == "gap") {  // accelerations of one sign and a small change of the speed: that has a gap of its own
                const double j = l.j_max; q.current.a = R::draw(.1, 1) * R::sign() * l.a_max, q.target.a = std::copysign(R::draw(.1, 1) * l.a_max, q.current.a);
                q.target.v = q.current.v + (q.target.a * std::fabs(q.target.a) - q.current.a * std::fabs(q.current.a)) / (2 * j) * (this->random() & 1 ? 1 + R::sign() * pow10(-16, -2) : R::draw(.5, 1.5));
                q.target.p = q.current.p + R::draw(-1, 1) * pow10(-4, 0); if (fits(q)) return q; continue;
            }
            if (k == "gap tie") { q = trap("gap", jerk); if (to_tie(q)) return q; continue; }
            if (k == "wide") {
                l.v_max = pow10(-6, 8.9), l.a_max = pow10(-6, 8.9), l.j_max = jerk ? pow10(-6, 8.9) : INFINITY;
                const double a = jerk ? std::min(l.a_max, std::sqrt(l.v_max) * std::sqrt(l.j_max)) : 0; q.current.v = R::draw(-1, 1) * l.v_max, q.target.v = R::draw(-1, 1) * l.v_max, q.current.a = R::draw(-1, 1) * a, q.target.a = R::draw(-1, 1) * a;
                if (this->random() & 1) q.current.v = q.current.a = 0; if (this->random() & 1) q.target.v = q.target.a = 0;
                q.current.p = this->random() & 1 ? 0 : R::draw(-3, 3), q.target.p = q.current.p + R::sign() * l.v_max * pow10(-6, 3); if (fits(q)) return q; continue;
            }
            if (k == "wide tie") { q = trap("wide", jerk); if (to_tie(q)) return q; continue; }
            if (k == "wide again") { q = trap("wide", jerk); if (at(q, R::draw(0, 1), 0)) return q; continue; }
            if (k == "beside") { q.current.v = q.current.a = q.target.v = q.target.a = 0; q.target.p = q.current.p + R::sign() * pow10(-12, -1); return q; }  // a small move beside a long one
            if (k == "beside, moving") { const double f = pow10(-9, -1); q.current.v *= f, q.current.a *= f, q.target.v *= f, q.target.a *= f; q.target.p = q.current.p + (q.target.p - q.current.p) * f; return q; }
            fprintf(stderr, "no kind %s\n", k.c_str()), exit(1);
        }
    }
    Joints ask(const std::string &kind, bool jerk) {
        if (kind[0] == '+') { Joints j; for (auto &q : j) q = trap(kind.substr(1), jerk); return j; }
        if (kind[0] == '-') { Joints j; for (auto &q : j) q = trap(kind.substr(1), jerk); j[0] = R::joint(false, false, jerk); return j; }
        if (kind[0] == '1') { Joints j; for (auto &q : j) q = both(jerk); j[this->random() % N] = trap(kind.substr(1), jerk); return j; }
        return R::request(kind, jerk);
    }
};

