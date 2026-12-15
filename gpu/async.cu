#include "blur_common.cuh"
#include <chrono>

__global__ void band_blur(const unsigned char* input, unsigned char* output,
                          int width, int source_rows, int output_y0,
                          int source_y0, int output_rows) {
    // A 32x16 output tile plus a two-pixel halo on each side is 36x20.
    __shared__ unsigned char tile[20][36];
    const int linear_thread = threadIdx.y * blockDim.x + threadIdx.x;
    for (int index = linear_thread; index < 20 * 36;
         index += blockDim.x * blockDim.y) {
        const int tile_x = index % 36;
        const int tile_y = index / 36;
        const int global_x = max(0, min(width - 1, blockIdx.x * 32 + tile_x - 2));
        const int global_y = max(
            0, min(width - 1, output_y0 + blockIdx.y * 16 + tile_y - 2));
        const int local_source_y = max(
            0, min(source_rows - 1, global_y - source_y0));
        tile[tile_y][tile_x] = input[local_source_y * width + global_x];
    }
    __syncthreads();

    const int x = blockIdx.x * 32 + threadIdx.x;
    const int local_y = blockIdx.y * 16 + threadIdx.y;
    if (x >= width || local_y >= output_rows) return;
    int sum = 0;
    for (int dy = 0; dy < 5; ++dy)
        for (int dx = 0; dx < 5; ++dx)
            sum += tile[threadIdx.y + dy][threadIdx.x + dx];
    output[local_y * width + x] = static_cast<unsigned char>(sum / 25);
}

int main(int argc, char** argv) {
    try {
        if (argc < 3) throw std::runtime_error("usage: async input.raw output.raw [width] [roll]");
        const int width = argc > 3 ? std::stoi(argv[3]) : 4096;
        const std::string roll = argc > 4 ? argv[4] : "SP23-BCS-084";
        const size_t image_bytes = static_cast<size_t>(width) * width;
        auto source = read_raw(argv[1], width);
        unsigned char *pinned_input = nullptr, *pinned_output = nullptr;
        cuda_check(cudaHostAlloc(reinterpret_cast<void**>(&pinned_input), image_bytes, cudaHostAllocDefault));
        cuda_check(cudaHostAlloc(reinterpret_cast<void**>(&pinned_output), image_bytes, cudaHostAllocDefault));
        std::copy(source.begin(), source.end(), pinned_input);
        cudaStream_t streams[4];
        cudaEvent_t kernel_start[4], kernel_end[4];
        unsigned char *device_input[4]{}, *device_output[4]{};
        int output_y0[4]{}, source_y0[4]{}, output_rows[4]{}, source_rows[4]{};
        const int base_rows = (width + 3) / 4;
        for (int band = 0; band < 4; ++band) {
            output_y0[band] = band * base_rows;
            output_rows[band] = std::max(0, std::min(base_rows, width - output_y0[band]));
            source_y0[band] = std::max(0, output_y0[band] - 2);
            const int source_y1 = std::min(width, output_y0[band] + output_rows[band] + 2);
            source_rows[band] = std::max(0, source_y1 - source_y0[band]);
            cuda_check(cudaStreamCreate(&streams[band]));
            cuda_check(cudaEventCreate(&kernel_start[band]));
            cuda_check(cudaEventCreate(&kernel_end[band]));
            if (output_rows[band] == 0) continue;
            cuda_check(cudaMalloc(reinterpret_cast<void**>(&device_input[band]),
                                  static_cast<size_t>(source_rows[band]) * width));
            cuda_check(cudaMalloc(reinterpret_cast<void**>(&device_output[band]),
                                  static_cast<size_t>(output_rows[band]) * width));
        }

        const auto wall_start = std::chrono::steady_clock::now();
        for (int band = 0; band < 4; ++band) {
            if (output_rows[band] == 0) continue;
            const size_t input_offset = static_cast<size_t>(source_y0[band]) * width;
            const size_t input_bytes = static_cast<size_t>(source_rows[band]) * width;
            const size_t output_offset = static_cast<size_t>(output_y0[band]) * width;
            const size_t output_bytes = static_cast<size_t>(output_rows[band]) * width;
            cuda_check(cudaMemcpyAsync(device_input[band], pinned_input + input_offset,
                                       input_bytes, cudaMemcpyHostToDevice, streams[band]));
            cuda_check(cudaEventRecord(kernel_start[band], streams[band]));
            dim3 block(32, 16), grid((width + 31) / 32, (output_rows[band] + 15) / 16);
            band_blur<<<grid, block, 0, streams[band]>>>(
                device_input[band], device_output[band], width, source_rows[band],
                output_y0[band], source_y0[band], output_rows[band]);
            cuda_check(cudaGetLastError());
            cuda_check(cudaEventRecord(kernel_end[band], streams[band]));
            cuda_check(cudaMemcpyAsync(pinned_output + output_offset, device_output[band],
                                       output_bytes, cudaMemcpyDeviceToHost, streams[band]));
        }
        float kernel_ms = 0;
        for (int band = 0; band < 4; ++band) {
            cuda_check(cudaStreamSynchronize(streams[band]));
            if (output_rows[band] > 0) {
                float band_ms = 0;
                cuda_check(cudaEventElapsedTime(&band_ms, kernel_start[band], kernel_end[band]));
                kernel_ms += band_ms;
            }
        }
        const auto wall_end = std::chrono::steady_clock::now();
        const double async_ms =
            std::chrono::duration<double, std::milli>(wall_end - wall_start).count();
        std::vector<unsigned char> result(pinned_output, pinned_output + image_bytes);
        write_raw(argv[2], result);
        write_metrics("async", width, kernel_ms, async_ms, roll);
        for (int band = 0; band < 4; ++band) {
            if (device_input[band]) cudaFree(device_input[band]);
            if (device_output[band]) cudaFree(device_output[band]);
            cudaEventDestroy(kernel_start[band]); cudaEventDestroy(kernel_end[band]);
            cudaStreamDestroy(streams[band]);
        }
        cudaFreeHost(pinned_input); cudaFreeHost(pinned_output);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << std::endl;
        return 1;
    }
}
