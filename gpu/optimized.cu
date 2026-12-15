#include "blur_common.cuh"

__global__ void tiled_blur(const unsigned char* input, unsigned char* output, int width) {
    __shared__ unsigned char tile[20][20];
    const int tid = threadIdx.y * blockDim.x + threadIdx.x;
    for (int index = tid; index < 400; index += blockDim.x * blockDim.y) {
        const int sx = index % 20;
        const int sy = index / 20;
        const int gx = max(0, min(width - 1, blockIdx.x * 16 + sx - 2));
        const int gy = max(0, min(width - 1, blockIdx.y * 16 + sy - 2));
        tile[sy][sx] = input[gy * width + gx];
    }
    __syncthreads();
    const int x = blockIdx.x * 16 + threadIdx.x;
    const int y = blockIdx.y * 16 + threadIdx.y;
    if (x >= width || y >= width) return;
    int sum = 0;
    for (int dy = 0; dy < 5; ++dy)
        for (int dx = 0; dx < 5; ++dx)
            sum += tile[threadIdx.y + dy][threadIdx.x + dx];
    output[y * width + x] = static_cast<unsigned char>(sum / 25);
}

int main(int argc, char** argv) {
    try {
        if (argc < 3) throw std::runtime_error("usage: optimized input.raw output.raw [width] [roll]");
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
        tiled_blur<<<grid, block>>>(device_input, device_output, width);
        cuda_check(cudaGetLastError()); cuda_check(cudaEventRecord(end)); cuda_check(cudaEventSynchronize(end));
        float kernel_ms = 0;
        cuda_check(cudaEventElapsedTime(&kernel_ms, begin, end));
        cuda_check(cudaMemcpy(result.data(), device_output, result.size(), cudaMemcpyDeviceToHost));
        write_raw(argv[2], result);
        write_metrics("optimized", width, kernel_ms, -1.0, roll);
        cudaFree(device_input); cudaFree(device_output);
        cudaEventDestroy(begin); cudaEventDestroy(end);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << std::endl;
        return 1;
    }
}
