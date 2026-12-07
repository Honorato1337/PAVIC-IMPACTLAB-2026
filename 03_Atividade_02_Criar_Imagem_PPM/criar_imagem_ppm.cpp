// Atividade 02: Criar Imagem PPM (Formato P3 - ASCII RGB)
// Grupo: Luiz Fernando de Sousa, Vitor Rodrigues, Roques e Michael Arnol Mamani Marocco
// Professor: Antonio Souto Rodriguez

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>

static int clampColor(double value) {
    int rounded = static_cast<int>(std::round(value));
    return std::max(0, std::min(255, rounded));
}

int main() {
    const int width = 640;
    const int height = 360;
    const int maxColor = 255;
    const std::string outputPath = "imagem_criada.ppm";

    std::cout << "=================================================================\n";
    std::cout << "  Atividade 02: Criar Imagem PPM (Formato P3)\n";
    std::cout << "  Grupo: Luiz Fernando, Vitor Rodrigues, Roques, Michael Marocco\n";
    std::cout << "=================================================================\n";

    std::ofstream image(outputPath);
    if (!image.is_open()) {
        std::cerr << "Erro: nao foi possivel criar o arquivo " << outputPath << std::endl;
        return 1;
    }

    // Cabecalho PPM P3: formato, largura altura, valor maximo RGB
    image << "P3\n";
    image << width << " " << height << "\n";
    image << maxColor << "\n";

    const double sunX = width * 0.72;
    const double sunY = height * 0.34;
    const double sunRadius = height * 0.14;

    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const double nx = static_cast<double>(x) / (width - 1);

            double r = 0.0;
            double g = 0.0;
            double b = 0.0;

            // Linha do horizonte em 65% da altura
            const int horizonY = static_cast<int>(height * 0.65);

            // Perfil suave de montanhas acima do horizonte
            const double mountainA = horizonY - (45.0 + 38.0 * std::sin(nx * 7.0) + 18.0 * std::cos(nx * 15.0));
            const double mountainB = horizonY - (22.0 + 26.0 * std::sin(nx * 9.5 + 1.4));

            if (y < horizonY) {
                // Ceu em degrade crepuscular
                const double skyT = static_cast<double>(y) / horizonY;
                r = 18.0 + 215.0 * std::pow(skyT, 1.35);
                g = 35.0 + 125.0 * skyT;
                b = 95.0 + 75.0 * (1.0 - skyT);

                // Sol com halo radial suave
                const double dx = x - sunX;
                const double dy = y - sunY;
                const double dist = std::sqrt(dx * dx + dy * dy);
                if (dist < sunRadius) {
                    r = 255.0;
                    g = 242.0;
                    b = 175.0;
                } else if (dist < sunRadius * 2.8) {
                    const double glow = 1.0 - (dist - sunRadius) / (sunRadius * 1.8);
                    const double factor = glow * glow * 0.75;
                    r = r + (255.0 - r) * factor;
                    g = g + (195.0 - g) * factor;
                    b = b + (90.0 - b) * factor;
                }

                // Montanha distante e montanha proxima
                if (y >= mountainA) {
                    r = 46.0;
                    g = 58.0;
                    b = 88.0;
                }
                if (y >= mountainB) {
                    r = 24.0;
                    g = 34.0;
                    b = 54.0;
                }
            } else {
                // Lago com reflexo ondulado do sol e degrade profundo
                const double waterT = static_cast<double>(y - horizonY) / (height - horizonY);
                r = 22.0 * (1.0 - waterT) + 8.0 * waterT;
                g = 52.0 * (1.0 - waterT) + 20.0 * waterT;
                b = 88.0 * (1.0 - waterT) + 42.0 * waterT;

                const double wave = std::sin(y * 0.45 + nx * 12.0) * 18.0;
                const double refDist = std::abs(x - (sunX + wave));
                const double refWidth = sunRadius * (0.85 + waterT * 1.4);
                if (refDist < refWidth && (y % 4 != 0)) {
                    const double refStrength = (1.0 - refDist / refWidth) * (1.0 - waterT * 0.65);
                    r = r + (255.0 - r) * refStrength;
                    g = g + (180.0 - g) * refStrength;
                    b = b + (75.0 - b) * refStrength;
                }
            }

            // Barra de calibracao RGB no canto inferior esquerdo
            if (x >= 20 && x < 200 && y >= height - 42 && y < height - 16) {
                const int barIndex = (x - 20) / 30;
                if (barIndex == 0) { r = 235; g = 45;  b = 45;  }
                else if (barIndex == 1) { r = 45;  g = 210; b = 75;  }
                else if (barIndex == 2) { r = 45;  g = 125; b = 245; }
                else if (barIndex == 3) { r = 245; g = 210; b = 45;  }
                else if (barIndex == 4) { r = 245; g = 245; b = 245; }
                else { r = 20;  g = 20;  b = 20;  }
            }

            image << clampColor(r) << " " << clampColor(g) << " " << clampColor(b);
            if (x + 1 < width) {
                image << " ";
            }
        }
        image << "\n";
    }

    image.close();

    std::cout << "Imagem gerada com sucesso: " << outputPath << "\n";
    std::cout << "Dimensoes: " << width << "x" << height
              << " (" << (width * height) << " pixels)\n";
    return 0;
}
