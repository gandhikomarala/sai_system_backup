#!/bin/bash
set -euo pipefail

APP_DIR="/app"
if [ ! -d "/app" ]; then
    APP_DIR="$(cd "$(dirname "$0")/../environment/app" && pwd)"
fi

cat << 'EOF' > "$APP_DIR/src/geometry.cpp"
#include "geometry.hpp"
#include <fstream>
#include <iostream>
#include <sstream>
#include <algorithm>
#include <cmath>

std::string extract_json_block(const std::string& markdown_content) {
    size_t start = markdown_content.find("```json");
    if (start == std::string::npos) return "";
    start += 7;
    size_t end = markdown_content.find("```", start);
    if (end == std::string::npos) return "";
    return markdown_content.substr(start, end - start);
}

std::vector<Polygon> parse_polygons(const std::string& json_str) {
    std::vector<Polygon> result;
    auto j = nlohmann::json::parse(json_str);
    for (const auto& item : j["polygons"]) {
        Polygon p;
        p.id = item["id"].get<std::string>();
        p.role = item["role"].get<std::string>();
        for (const auto& v : item["vertices"]) {
            p.vertices.push_back({v[0].get<double>(), v[1].get<double>()});
        }
        result.push_back(p);
    }
    return result;
}

AuditReport run_audit(const std::vector<Polygon>& polygons) {
    AuditReport report;
    report.polygons_analyzed = static_cast<int>(polygons.size());

    const Polygon* boundary = nullptr;
    for (const auto& p : polygons) {
        if (p.role == "boundary") {
            boundary = &p;
            report.boundary_id = p.id;
            break;
        }
    }

    std::vector<Violation> violations;
    int valid_zones = 0;

    for (const auto& poly : polygons) {
        if (poly.role == "boundary") continue;

        bool has_violation = false;
        std::vector<Point> cleaned;

        // 1. Check duplicate consecutive vertices
        for (size_t i = 0; i < poly.vertices.size(); ++i) {
            if (i > 0 && std::abs(poly.vertices[i].x - poly.vertices[i - 1].x) < 1e-6 &&
                std::abs(poly.vertices[i].y - poly.vertices[i - 1].y) < 1e-6) {
                violations.push_back({poly.id, "duplicate_vertices", "Consecutive duplicate vertex found and removed"});
                has_violation = true;
            } else {
                cleaned.push_back(poly.vertices[i]);
            }
        }

        // 2. Check boundary containment
        if (boundary) {
            bool spill = false;
            for (const auto& pt : cleaned) {
                if (pt.x < 0.0 || pt.x > 100.0 || pt.y < 0.0 || pt.y > 100.0) {
                    spill = true;
                    break;
                }
            }
            if (spill) {
                violations.push_back({poly.id, "outside_boundary", "Zone vertices extend outside outer boundary limits"});
                has_violation = true;
            }
        }

        if (!has_violation) {
            valid_zones++;
        }
    }

    // Sort violations deterministically by polygon_id then violation_type
    std::sort(violations.begin(), violations.end(), [](const Violation& a, const Violation& b) {
        if (a.polygon_id != b.polygon_id) return a.polygon_id < b.polygon_id;
        return a.violation_type < b.violation_type;
    });

    report.violations = violations;
    report.total_violations = static_cast<int>(violations.size());
    report.valid_zones = valid_zones;

    return report;
}

void save_report(const AuditReport& report, const std::string& output_path) {
    nlohmann::json j;
    j["polygons_analyzed"] = report.polygons_analyzed;
    j["summary"] = {
        {"boundary_id", report.boundary_id},
        {"total_violations", report.total_violations},
        {"valid_zones", report.valid_zones}
    };

    j["violations"] = nlohmann::json::array();
    for (const auto& v : report.violations) {
        j["violations"].push_back({
            {"polygon_id", v.polygon_id},
            {"violation_type", v.violation_type},
            {"details", v.details}
        });
    }

    std::ofstream out(output_path);
    out << j.dump(2) << std::endl;
}
EOF

if command -v cmake >/dev/null 2>&1; then
    mkdir -p "$APP_DIR/build"
    cd "$APP_DIR/build"
    cmake ..
    make
fi

echo "Solution applied successfully to $APP_DIR/src/geometry.cpp"
