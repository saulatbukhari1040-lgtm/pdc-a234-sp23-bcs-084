#pragma once
#include <cuda_runtime.h>
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

inline void cuda_check(cudaError_t status) {
    if (status != cudaSuccess) {
        throw std::runtime_error(cudaGetErrorString(status));
    }
}

inline std::vector<unsigned char> read_raw(const std::string& path, int width) {
    std::vector<unsigned char> pixels(static_cast<size_t>(width) * width);
    std::ifstream input(path, std::ios::binary);
    if (!input || !input.read(reinterpret_cast<char*>(pixels.data()), pixels.size())) {
        throw std::runtime_error("Unable to read the complete raw image");
    }
    return pixels;
}

inline void write_raw(const std::string& path, const std::vector<unsigned char>& pixels) {
    std::ofstream output(path, std::ios::binary);
    output.write(reinterpret_cast<const char*>(pixels.data()), pixels.size());
    if (!output) throw std::runtime_error("Unable to write output image");
}

inline std::string device_name() {
    int device = 0;
    cudaDeviceProp properties{};
    cuda_check(cudaGetDevice(&device));
    cuda_check(cudaGetDeviceProperties(&properties, device));
    return properties.name;
}

inline double read_naive_kernel_ms() {
    std::ifstream input("gpu/naive/kernel_metrics.json");
    if (!input) return -1.0;
    const std::string contents((std::istreambuf_iterator<char>(input)),
                               std::istreambuf_iterator<char>());
    const std::string key = "\"kernel_ms\"";
    const size_t key_pos = contents.find(key);
    if (key_pos == std::string::npos) return -1.0;
    const size_t value_pos = contents.find(':', key_pos);
    if (value_pos == std::string::npos) return -1.0;
    const size_t first = contents.find_first_not_of(" \t\r\n", value_pos + 1);
    if (first == std::string::npos || contents.compare(first, 4, "null") == 0)
        return -1.0;
    try {
        return std::stod(contents.substr(first));
    } catch (...) {
        return -1.0;
    }
}

inline void write_metrics(const std::string& version, int width, double kernel_ms,
                          double async_ms = -1.0,
                          const std::string& roll = "SP23-BCS-084") {
    const std::string name = "gpu/" + version + "/kernel_metrics.json";
    const double baseline = version == "naive" ? kernel_ms : read_naive_kernel_ms();
    std::ofstream output(name);
    if (!output) throw std::runtime_error("Unable to write GPU metrics file: " + name);
    output << std::fixed << std::setprecision(6);
    output << "{\n  \"roll\": \"" << roll << "\",\n"
           << "  \"version\": \"" << version << "\",\n"
           << "  \"image_size\": \"" << width << "x" << width << "\",\n"
           << "  \"gpu\": \"" << device_name() << "\",\n"
           << "  \"kernel_ms\": " << kernel_ms << ",\n"
           << "  \"speedup_vs_naive\": ";
    if (baseline > 0.0 && kernel_ms > 0.0) output << baseline / kernel_ms;
    else output << "null";
    if (async_ms >= 0.0) output << ",\n  \"async_ms\": " << async_ms;
    output << "\n}\n";
}
