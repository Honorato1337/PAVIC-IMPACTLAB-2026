// Atividade 02: Processamento de Imagens JPG com a Biblioteca STB (Sequencial e Multithread)
// Grupo: Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco
// Professor: Antonio Souto Rodriguez

#define STB_IMAGE_IMPLEMENTATION
#include "stb_image.h"

#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "stb_image_write.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

namespace {

// Aplica filtro de tons de verde em um intervalo de linhas [yInicio, yFim)
void processarTonsDeVerdeIntervalo(
    const unsigned char* src,
    unsigned char* dst,
    int width,
    int channels,
    int yInicio,
    int yFim
) {
    for (int y = yInicio; y < yFim; ++y) {
        const size_t rowOffset = static_cast<size_t>(y) * width * channels;
        for (int x = 0; x < width; ++x) {
            const size_t idx = rowOffset + static_cast<size_t>(x) * channels;
            const double r = static_cast<double>(src[idx + 0]);
            const double g = static_cast<double>(src[idx + 1]);
            const double b = static_cast<double>(src[idx + 2]);

            const int luminancia = std::max(0, std::min(255, static_cast<int>(std::round(0.299 * r + 0.587 * g + 0.114 * b))));
            dst[idx + 0] = 0;
            dst[idx + 1] = static_cast<unsigned char>(luminancia);
            dst[idx + 2] = 0;
        }
    }
}

// Aplica inversao de cores RGB em um intervalo de linhas [yInicio, yFim)
void processarInversaoIntervalo(
    const unsigned char* src,
    unsigned char* dst,
    int width,
    int channels,
    int yInicio,
    int yFim
) {
    for (int y = yInicio; y < yFim; ++y) {
        const size_t rowOffset = static_cast<size_t>(y) * width * channels;
        for (int x = 0; x < width; ++x) {
            const size_t idx = rowOffset + static_cast<size_t>(x) * channels;
            dst[idx + 0] = static_cast<unsigned char>(255 - src[idx + 0]);
            dst[idx + 1] = static_cast<unsigned char>(255 - src[idx + 1]);
            dst[idx + 2] = static_cast<unsigned char>(255 - src[idx + 2]);
        }
    }
}

}  // namespace

// ============================================================================
// PARTE 1: Processamento Sequencial
// ============================================================================
double filtroTonsDeVerdeSequencial(const unsigned char* src, unsigned char* dst, int width, int height, int channels) {
    const auto inicio = std::chrono::high_resolution_clock::now();
    processarTonsDeVerdeIntervalo(src, dst, width, channels, 0, height);
    const auto fim = std::chrono::high_resolution_clock::now();
    return std::chrono::duration<double, std::milli>(fim - inicio).count();
}

double filtroInverterCoresSequencial(const unsigned char* src, unsigned char* dst, int width, int height, int channels) {
    const auto inicio = std::chrono::high_resolution_clock::now();
    processarInversaoIntervalo(src, dst, width, channels, 0, height);
    const auto fim = std::chrono::high_resolution_clock::now();
    return std::chrono::duration<double, std::milli>(fim - inicio).count();
}

// ============================================================================
// PARTE 2: Processamento Multithread (std::thread)
// ============================================================================
double filtroTonsDeVerdeMultithread(
    const unsigned char* src,
    unsigned char* dst,
    int width,
    int height,
    int channels,
    int numThreads
) {
    const int threadsAtivas = std::max(1, std::min(numThreads, height));
    const auto inicio = std::chrono::high_resolution_clock::now();

    std::vector<std::thread> workers;
    workers.reserve(static_cast<size_t>(threadsAtivas));
    for (int t = 0; t < threadsAtivas; ++t) {
        const int yInicio = (t * height) / threadsAtivas;
        const int yFim = ((t + 1) * height) / threadsAtivas;
        workers.emplace_back(processarTonsDeVerdeIntervalo, src, dst, width, channels, yInicio, yFim);
    }
    for (auto& w : workers) {
        w.join();
    }

    const auto fim = std::chrono::high_resolution_clock::now();
    return std::chrono::duration<double, std::milli>(fim - inicio).count();
}

double filtroInverterCoresMultithread(
    const unsigned char* src,
    unsigned char* dst,
    int width,
    int height,
    int channels,
    int numThreads
) {
    const int threadsAtivas = std::max(1, std::min(numThreads, height));
    const auto inicio = std::chrono::high_resolution_clock::now();

    std::vector<std::thread> workers;
    workers.reserve(static_cast<size_t>(threadsAtivas));
    for (int t = 0; t < threadsAtivas; ++t) {
        const int yInicio = (t * height) / threadsAtivas;
        const int yFim = ((t + 1) * height) / threadsAtivas;
        workers.emplace_back(processarInversaoIntervalo, src, dst, width, channels, yInicio, yFim);
    }
    for (auto& w : workers) {
        w.join();
    }

    const auto fim = std::chrono::high_resolution_clock::now();
    return std::chrono::duration<double, std::milli>(fim - inicio).count();
}

static size_t contarDiferencas(const std::vector<unsigned char>& a, const std::vector<unsigned char>& b) {
    size_t diffs = 0;
    for (size_t i = 0; i < a.size(); ++i) {
        if (a[i] != b[i]) {
            ++diffs;
        }
    }
    return diffs;
}

int main(int argc, char* argv[]) {
    const std::string caminhoEntrada = (argc >= 2) ? argv[1] : "imagem.jpg";

    int width = 0;
    int height = 0;
    int bpp = 0;
    const int channels = STBI_rgb;  // Forca 3 canais (R, G, B) na memoria

    unsigned char* img = stbi_load(caminhoEntrada.c_str(), &width, &height, &bpp, STBI_rgb);
    if (img == nullptr) {
        std::cerr << "Erro ao carregar a imagem '" << caminhoEntrada << "': "
                  << stbi_failure_reason() << std::endl;
        return 1;
    }

    const size_t totalBytes = static_cast<size_t>(width) * static_cast<size_t>(height) * channels;
    const unsigned int hwThreads = std::thread::hardware_concurrency();
    const int numThreads = (hwThreads > 0) ? static_cast<int>(hwThreads) : 4;

    std::vector<unsigned char> verdeSeq(totalBytes);
    std::vector<unsigned char> verdeMt(totalBytes);
    std::vector<unsigned char> invSeq(totalBytes);
    std::vector<unsigned char> invMt(totalBytes);

    // Execucao dos filtros (Sequencial e Multithread)
    const double tVerdeSeq = filtroTonsDeVerdeSequencial(img, verdeSeq.data(), width, height, channels);
    const double tVerdeMt  = filtroTonsDeVerdeMultithread(img, verdeMt.data(), width, height, channels, numThreads);

    const double tInvSeq   = filtroInverterCoresSequencial(img, invSeq.data(), width, height, channels);
    const double tInvMt    = filtroInverterCoresMultithread(img, invMt.data(), width, height, channels, numThreads);

    // Validacao de equivalencia exata entre Sequencial e Multithread
    const size_t diffVerde = contarDiferencas(verdeSeq, verdeMt);
    const size_t diffInv   = contarDiferencas(invSeq, invMt);

    // Salvamento nos formatos JPG (qualidade 100) e PNG
    const int ok1 = stbi_write_jpg("saida_verde_seq.jpg", width, height, channels, verdeSeq.data(), 100);
    const int ok2 = stbi_write_png("saida_verde_mt.png", width, height, channels, verdeMt.data(), width * channels);
    const int ok3 = stbi_write_jpg("saida_invertida_seq.jpg", width, height, channels, invSeq.data(), 100);
    const int ok4 = stbi_write_png("saida_invertida_mt.png", width, height, channels, invMt.data(), width * channels);

    stbi_image_free(img);

    if (!ok1 || !ok2 || !ok3 || !ok4) {
        std::cerr << "Erro ao salvar uma ou mais imagens de saida." << std::endl;
        return 1;
    }

    const double speedupVerde = (tVerdeMt > 0.0) ? (tVerdeSeq / tVerdeMt) : 0.0;
    const double speedupInv   = (tInvMt > 0.0) ? (tInvSeq / tInvMt) : 0.0;
    const double eficVerde    = (speedupVerde / numThreads) * 100.0;
    const double eficInv      = (speedupInv / numThreads) * 100.0;

    std::cout << std::fixed << std::setprecision(3);
    std::cout << "=====================================================================\n";
    std::cout << " Atividade 02: Processamento STB (Sequencial vs Multithread)\n";
    std::cout << " Grupo: Luiz Fernando, Vitor Rodrigues, Roques e Michael Marocco\n";
    std::cout << "=====================================================================\n";
    std::cout << "Imagem: " << caminhoEntrada << " | " << width << "x" << height
              << " | Canais originais: " << bpp << " -> RGB(" << channels << ")\n";
    std::cout << "Threads utilizadas (Multithread): " << numThreads << "\n\n";

    std::cout << "[Filtro 1: Tons de Verde]\n";
    std::cout << "  Sequencial : " << std::setw(8) << tVerdeSeq << " ms\n";
    std::cout << "  Multithread: " << std::setw(8) << tVerdeMt  << " ms"
              << "  | Speedup: " << std::setprecision(2) << speedupVerde << "x"
              << "  | Eficiencia: " << eficVerde << "%\n";
    std::cout << "  Diferencas pixel-a-pixel (Seq vs MT): " << diffVerde << "\n\n";

    std::cout << std::setprecision(3);
    std::cout << "[Filtro 2: Inverter Cores]\n";
    std::cout << "  Sequencial : " << std::setw(8) << tInvSeq << " ms\n";
    std::cout << "  Multithread: " << std::setw(8) << tInvMt  << " ms"
              << "  | Speedup: " << std::setprecision(2) << speedupInv << "x"
              << "  | Eficiencia: " << eficInv << "%\n";
    std::cout << "  Diferencas pixel-a-pixel (Seq vs MT): " << diffInv << "\n\n";

    std::cout << "Arquivos salvos:\n";
    std::cout << "  - saida_verde_seq.jpg\n";
    std::cout << "  - saida_verde_mt.png\n";
    std::cout << "  - saida_invertida_seq.jpg\n";
    std::cout << "  - saida_invertida_mt.png\n";

    return (diffVerde == 0 && diffInv == 0) ? 0 : 2;
}
