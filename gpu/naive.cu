#include "blur_common.cuh"
#include <chrono>

__global__ void naive_blur(const unsigned char* input, unsigned char* output, int width) {
    const int x = blockIdx.x * blockDim.x + threadIdx.x;
    const int y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= width || y >= width) return;
    int sum = 0;
    for (int dy = -2; dy <= 2; ++dy) {
        const int yy = max(0, min(width - 1, y + dy));
        for (int dx = -2; dx <= 2; ++dx) {
            const int xx = max(0, min(width - 1, x + dx));
            sum += input[yy * width + xx];
        }
    }
    output[y * width + x] = static_cast<unsigned char>(sum / 25);
}

int main(int argc, char** argv) {
    try {
        if (argc < 3) throw std::runtime_error("usage: naive input.raw output.raw [width] [roll]");
        const int width = argc > 3 ? std::stoi(argv[3]) : 4096;
        const std::string roll = argc > 4 ? argv[4] : "SP23-BCS-084";
        auto host = read_raw(argv[1], width);
        std::vector<unsigned char> result(host.size());
        unsigned char *device_input = nullptr, *device_output = nullptr;
        cuda_check(cudaMalloc(&device_input, host.size()));
        cuda_check(cudaMalloc(&device_output, host.size()));
        cuda_check(cudaMemcpy(device_input, host.data(), host.size(), cudaMemcpyHostToDevice));
        dim3 block(16, 16), grid((width + 15) / 16, (width + 15) / 16);
        cudaEvent_t begin, end;
        cuda_check(cudaEventCreate(&begin)); cuda_check(cudaEventCreate(&end));
        cuda_check(cudaEventRecord(begin));
        naive_blur<<<grid, block>>>(device_input, device_output, width);
        cuda_check(cudaGetLastError()); cuda_check(cudaEventRecord(end)); cuda_check(cudaEventSynchronize(end));
        float kernel_ms = 0;
        cuda_check(cudaEventElapsedTime(&kernel_ms, begin, end));
        cuda_check(cudaMemcpy(result.data(), device_output, result.size(), cudaMemcpyDeviceToHost));
        write_raw(argv[2], result);
        write_metrics("naive", width, kernel_ms, -1.0, roll);
        cudaFree(device_input); cudaFree(device_output);
        cudaEventDestroy(begin); cudaEventDestroy(end);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << std::endl;
        return 1;
    }
}
