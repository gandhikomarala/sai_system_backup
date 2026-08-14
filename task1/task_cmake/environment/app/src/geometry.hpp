#ifndef GEOMETRY_HPP
#define GEOMETRY_HPP

#include <string>
#include <vector>
#include <nlohmann/json.hpp>

struct Point {
    double x;
    double y;
};

struct Polygon {
    std::string id;
    std::string role; // "boundary" or "zone"
    std::vector<Point> vertices;
};

struct Violation {
    std::string polygon_id;
    std::string violation_type;
    std::string details;
};

struct AuditReport {
    int polygons_analyzed = 0;
    std::string boundary_id;
    int total_violations = 0;
    int valid_zones = 0;
    std::vector<Violation> violations;
};

std::string extract_json_block(const std::string& markdown_content);
std::vector<Polygon> parse_polygons(const std::string& json_str);
AuditReport run_audit(const std::vector<Polygon>& polygons);
void save_report(const AuditReport& report, const std::string& output_path);

#endif // GEOMETRY_HPP
