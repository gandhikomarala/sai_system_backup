#include "geometry.hpp"
#include <fstream>
#include <iostream>
#include <sstream>

int main(int argc, char* argv[]) {
    if (argc < 3) {
        std::cerr << "Usage: " << argv[0] << " <markdown_file> <output_json>" << std::endl;
        return 1;
    }

    std::string md_path = argv[1];
    std::string out_path = argv[2];

    std::ifstream in(md_path);
    if (!in.is_open()) {
        std::cerr << "Error: Could not open markdown file " << md_path << std::endl;
        return 1;
    }

    std::stringstream buffer;
    buffer << in.rdbuf();
    std::string content = buffer.str();

    std::string json_str = extract_json_block(content);
    if (json_str.empty()) {
        std::cerr << "Error: No fenced json block found in " << md_path << std::endl;
        return 1;
    }

    auto polygons = parse_polygons(json_str);
    auto report = run_audit(polygons);
    save_report(report, out_path);

    return 0;
}
