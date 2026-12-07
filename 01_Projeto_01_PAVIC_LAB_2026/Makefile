CXX      := g++
NVCC     := nvcc
CUDA_DIR := /usr/local/cuda

CXXFLAGS := -O3 -std=c++17 -fPIC -Wall -Wextra -pthread
OMPFLAGS := -fopenmp
NVCCFLAGS := -O3 -std=c++17 -arch=sm_120 -Xcompiler -fPIC

BUILD_DIR := build
TARGET    := $(BUILD_DIR)/libpavic_engine.so

.PHONY: all clean test

all: $(TARGET)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/cpu_filters.o: src/cpu_filters.cpp src/engine.h src/filter_math.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $(OMPFLAGS) -c $< -o $@

$(BUILD_DIR)/v4l2_camera.o: src/v4l2_camera.cpp src/engine.h | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) -c $< -o $@

$(BUILD_DIR)/cuda_filters.o: src/cuda_filters.cu src/engine.h src/filter_math.h | $(BUILD_DIR)
	$(NVCC) $(NVCCFLAGS) -c $< -o $@

$(TARGET): $(BUILD_DIR)/cpu_filters.o $(BUILD_DIR)/v4l2_camera.o $(BUILD_DIR)/cuda_filters.o
	$(CXX) -shared -fPIC $(OMPFLAGS) -pthread $^ -L$(CUDA_DIR)/lib64 -Wl,-rpath,$(CUDA_DIR)/lib64 -lcudart -o $@

clean:
	rm -rf $(BUILD_DIR)/*.o $(TARGET)

test: $(TARGET)
	python3 -m pytest -v tests/test_engine.py tests/test_gui_headless.py
