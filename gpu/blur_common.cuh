#pragma once
#include <cuda_runtime.h>
#include <algorithm>
#include <fstream>
#include <iostream>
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

inline void write_metrics(const std::string& version, int width, double kernel_ms,
                          double async_ms = -1.0) {
    const std::string name = "kernel_metrics_" + version + ".json";
    std::ofstream output(name);
    output << "{\n  \"version\": \"" << version << "\",\n"
           << "  \"image_size\": \"" << width << "x" << width << "\",\n"
           << "  \"gpu\": \"" << device_name() << "\",\n"
           << "  \"kernel_ms\": " << kernel_ms;
    if (async_ms >= 0.0) output << ",\n  \"async_ms\": " << async_ms;
    output << "\n}\n";
}
