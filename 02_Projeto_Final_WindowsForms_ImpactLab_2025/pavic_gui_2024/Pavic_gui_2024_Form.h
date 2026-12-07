#pragma once

#include "ImageProcessorWrapper.h"

namespace pavicgui2024 {

	using namespace System;
	using namespace System::ComponentModel;
	using namespace System::Collections;
	using namespace System::Windows::Forms;
	using namespace System::Data;
	using namespace System::Drawing;
	using namespace System::IO;

	public ref class Pavic_gui_2024_Form : public System::Windows::Forms::Form
	{
	private:
		ImageProcessorWrapper^ processor;
		bool videoRunning;
		double smoothedFps;

	public:
		Pavic_gui_2024_Form(void)
		{
			videoRunning = false;
			smoothedFps = 0.0;
			InitializeComponent();
			processor = gcnew ImageProcessorWrapper();
			PopulateSelectors();
		}

	protected:
		~Pavic_gui_2024_Form()
		{
			StopVideoPlayback();
			if (processor != nullptr) {
				delete processor;
				processor = nullptr;
			}
			if (components) {
				delete components;
			}
		}

	private:
		System::Windows::Forms::PictureBox^ pbox_input;
		System::Windows::Forms::PictureBox^ pbox_copy;
		System::Windows::Forms::PictureBox^ pbox_output;

		System::Windows::Forms::Label^ lblOrigTitle;
		System::Windows::Forms::Label^ lblCompTitle;
		System::Windows::Forms::Label^ lblOutTitle;

		System::Windows::Forms::Button^ bt_open;
		System::Windows::Forms::Button^ btSaveOutput;
		System::Windows::Forms::Button^ bt_close;
		System::Windows::Forms::Button^ bt_close_copy;
		System::Windows::Forms::Button^ bt_close_output;
		System::Windows::Forms::Button^ bt_exit;

		System::Windows::Forms::Button^ bt_filter_bw;
		System::Windows::Forms::Button^ bt_filter_Sepia;
		System::Windows::Forms::Button^ bt_filter_Sepia_MultiThread;
		System::Windows::Forms::Button^ btCuda;
		System::Windows::Forms::Button^ btGaussianCuda;
		System::Windows::Forms::Button^ btSobelCuda;
		System::Windows::Forms::Button^ btInvertCuda;
		System::Windows::Forms::Button^ btMixedCuda;
		System::Windows::Forms::Button^ btHistogram;

		System::Windows::Forms::ComboBox^ cmbCompareFilter;
		System::Windows::Forms::Button^ btCompareAll;

		System::Windows::Forms::Label^ lb_timer;
		System::Windows::Forms::Label^ lblCpuTime;
		System::Windows::Forms::Label^ lblMtTime;
		System::Windows::Forms::Label^ lblCudaTime;
		System::Windows::Forms::Label^ lblSpeedup;

		System::Windows::Forms::ListView^ lvResults;

		// Atividade Extra: Video / Webcam em Tempo Real
		System::Windows::Forms::Button^ btOpenVideo;
		System::Windows::Forms::Button^ btWebcam;
		System::Windows::Forms::Button^ btDemoVideo;
		System::Windows::Forms::Button^ btStopVideo;
		System::Windows::Forms::ComboBox^ cmbVideoFilter;
		System::Windows::Forms::ComboBox^ cmbVideoMode;
		System::Windows::Forms::Label^ lblVideoFps;
		System::Windows::Forms::Timer^ videoTimer;

		System::ComponentModel::IContainer^ components;

#pragma region Windows Form Designer generated code
		void InitializeComponent(void)
		{
			this->components = (gcnew System::ComponentModel::Container());
			this->pbox_input = (gcnew System::Windows::Forms::PictureBox());
			this->pbox_copy = (gcnew System::Windows::Forms::PictureBox());
			this->pbox_output = (gcnew System::Windows::Forms::PictureBox());
			this->lblOrigTitle = (gcnew System::Windows::Forms::Label());
			this->lblCompTitle = (gcnew System::Windows::Forms::Label());
			this->lblOutTitle = (gcnew System::Windows::Forms::Label());

			this->bt_open = (gcnew System::Windows::Forms::Button());
			this->btSaveOutput = (gcnew System::Windows::Forms::Button());
			this->bt_close = (gcnew System::Windows::Forms::Button());
			this->bt_close_copy = (gcnew System::Windows::Forms::Button());
			this->bt_close_output = (gcnew System::Windows::Forms::Button());
			this->bt_exit = (gcnew System::Windows::Forms::Button());

			this->bt_filter_bw = (gcnew System::Windows::Forms::Button());
			this->bt_filter_Sepia = (gcnew System::Windows::Forms::Button());
			this->bt_filter_Sepia_MultiThread = (gcnew System::Windows::Forms::Button());
			this->btCuda = (gcnew System::Windows::Forms::Button());
			this->btGaussianCuda = (gcnew System::Windows::Forms::Button());
			this->btSobelCuda = (gcnew System::Windows::Forms::Button());
			this->btInvertCuda = (gcnew System::Windows::Forms::Button());
			this->btMixedCuda = (gcnew System::Windows::Forms::Button());
			this->btHistogram = (gcnew System::Windows::Forms::Button());

			this->cmbCompareFilter = (gcnew System::Windows::Forms::ComboBox());
			this->btCompareAll = (gcnew System::Windows::Forms::Button());

			this->lb_timer = (gcnew System::Windows::Forms::Label());
			this->lblCpuTime = (gcnew System::Windows::Forms::Label());
			this->lblMtTime = (gcnew System::Windows::Forms::Label());
			this->lblCudaTime = (gcnew System::Windows::Forms::Label());
			this->lblSpeedup = (gcnew System::Windows::Forms::Label());
			this->lvResults = (gcnew System::Windows::Forms::ListView());

			this->btOpenVideo = (gcnew System::Windows::Forms::Button());
			this->btWebcam = (gcnew System::Windows::Forms::Button());
			this->btDemoVideo = (gcnew System::Windows::Forms::Button());
			this->btStopVideo = (gcnew System::Windows::Forms::Button());
			this->cmbVideoFilter = (gcnew System::Windows::Forms::ComboBox());
			this->cmbVideoMode = (gcnew System::Windows::Forms::ComboBox());
			this->lblVideoFps = (gcnew System::Windows::Forms::Label());
			this->videoTimer = (gcnew System::Windows::Forms::Timer(this->components));

			(cli::safe_cast<System::ComponentModel::ISupportInitialize^>(this->pbox_input))->BeginInit();
			(cli::safe_cast<System::ComponentModel::ISupportInitialize^>(this->pbox_copy))->BeginInit();
			(cli::safe_cast<System::ComponentModel::ISupportInitialize^>(this->pbox_output))->BeginInit();
			this->SuspendLayout();

			// Form
			this->AutoScaleDimensions = System::Drawing::SizeF(6, 13);
			this->AutoScaleMode = System::Windows::Forms::AutoScaleMode::Font;
			this->BackColor = System::Drawing::Color::FromArgb(15, 23, 42);
			this->ForeColor = System::Drawing::Color::WhiteSmoke;
			this->ClientSize = System::Drawing::Size(1280, 760);
			this->MinimumSize = System::Drawing::Size(1120, 680);
			this->Name = L"Pavic_gui_2024_Form";
			this->Text = L"IMPACTLAB 2025 / PAVIC GUI 2026 - Grupo: Luiz Fernando, Vitor, Roques e Michael (Prof. Antonio Souto Rodriguez)";
			this->Load += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::Pavic_gui_2024_Form_Load);

			// Linha 1: Arquivo e acoes gerais
			this->bt_open->Location = System::Drawing::Point(12, 12);
			this->bt_open->Size = System::Drawing::Size(125, 34);
			this->bt_open->Text = L"Abrir Imagem";
			this->bt_open->BackColor = System::Drawing::Color::FromArgb(2, 132, 199);
			this->bt_open->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_open->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_open_Click);

			this->btSaveOutput->Location = System::Drawing::Point(145, 12);
			this->btSaveOutput->Size = System::Drawing::Size(125, 34);
			this->btSaveOutput->Text = L"Salvar Saida";
			this->btSaveOutput->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->btSaveOutput->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btSaveOutput->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btSaveOutput_Click);

			this->btHistogram->Location = System::Drawing::Point(278, 12);
			this->btHistogram->Size = System::Drawing::Size(130, 34);
			this->btHistogram->Text = L"Histograma RGB";
			this->btHistogram->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->btHistogram->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btHistogram->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btHistogram_Click);

			this->cmbCompareFilter->DropDownStyle = System::Windows::Forms::ComboBoxStyle::DropDownList;
			this->cmbCompareFilter->Location = System::Drawing::Point(430, 17);
			this->cmbCompareFilter->Size = System::Drawing::Size(210, 24);

			this->btCompareAll->Location = System::Drawing::Point(648, 12);
			this->btCompareAll->Size = System::Drawing::Size(270, 34);
			this->btCompareAll->Text = L"Comparar CPU vs Multi-Thread vs CUDA";
			this->btCompareAll->BackColor = System::Drawing::Color::FromArgb(101, 163, 13);
			this->btCompareAll->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btCompareAll->Font = (gcnew System::Drawing::Font(L"Segoe UI", 9.0f, System::Drawing::FontStyle::Bold));
			this->btCompareAll->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btCompareAll_Click);

			this->bt_close->Location = System::Drawing::Point(940, 12);
			this->bt_close->Size = System::Drawing::Size(105, 34);
			this->bt_close->Text = L"Limpar Tudo";
			this->bt_close->BackColor = System::Drawing::Color::FromArgb(51, 65, 85);
			this->bt_close->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_close->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_close_Click);

			this->bt_exit->Location = System::Drawing::Point(1178, 12);
			this->bt_exit->Size = System::Drawing::Size(90, 34);
			this->bt_exit->Text = L"Sair";
			this->bt_exit->BackColor = System::Drawing::Color::FromArgb(185, 28, 28);
			this->bt_exit->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_exit->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_exit_Click);

			// Linha 2: Botoes de Filtro (CPU vs Multi-Thread vs CUDA)
			this->bt_filter_bw->Location = System::Drawing::Point(12, 56);
			this->bt_filter_bw->Size = System::Drawing::Size(145, 36);
			this->bt_filter_bw->Text = L"P&&B (CPU 1T)";
			this->bt_filter_bw->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->bt_filter_bw->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_filter_bw->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_filter_bw_Click);

			this->bt_filter_Sepia->Location = System::Drawing::Point(165, 56);
			this->bt_filter_Sepia->Size = System::Drawing::Size(145, 36);
			this->bt_filter_Sepia->Text = L"Sepia (CPU 1T)";
			this->bt_filter_Sepia->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->bt_filter_Sepia->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_filter_Sepia->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_filter_Sepia_Click);

			this->bt_filter_Sepia_MultiThread->Location = System::Drawing::Point(318, 56);
			this->bt_filter_Sepia_MultiThread->Size = System::Drawing::Size(165, 36);
			this->bt_filter_Sepia_MultiThread->Text = L"Sepia (Multi-Thread)";
			this->bt_filter_Sepia_MultiThread->BackColor = System::Drawing::Color::FromArgb(109, 40, 217);
			this->bt_filter_Sepia_MultiThread->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_filter_Sepia_MultiThread->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_filter_Sepia_MultiThread_Click);

			this->btCuda->Location = System::Drawing::Point(491, 56);
			this->btCuda->Size = System::Drawing::Size(150, 36);
			this->btCuda->Text = L"Filter Sepia - CUDA";
			this->btCuda->BackColor = System::Drawing::Color::FromArgb(77, 124, 15);
			this->btCuda->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btCuda->Font = (gcnew System::Drawing::Font(L"Segoe UI", 8.5f, System::Drawing::FontStyle::Bold));
			this->btCuda->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btCuda_Click);

			this->btGaussianCuda->Location = System::Drawing::Point(649, 56);
			this->btGaussianCuda->Size = System::Drawing::Size(165, 36);
			this->btGaussianCuda->Text = L"Gaussian Blur 9x9 (CUDA)";
			this->btGaussianCuda->BackColor = System::Drawing::Color::FromArgb(77, 124, 15);
			this->btGaussianCuda->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btGaussianCuda->Font = (gcnew System::Drawing::Font(L"Segoe UI", 8.5f, System::Drawing::FontStyle::Bold));
			this->btGaussianCuda->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btGaussianCuda_Click);

			this->btSobelCuda->Location = System::Drawing::Point(822, 56);
			this->btSobelCuda->Size = System::Drawing::Size(150, 36);
			this->btSobelCuda->Text = L"Sobel Bordas (CUDA)";
			this->btSobelCuda->BackColor = System::Drawing::Color::FromArgb(77, 124, 15);
			this->btSobelCuda->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btSobelCuda->Font = (gcnew System::Drawing::Font(L"Segoe UI", 8.5f, System::Drawing::FontStyle::Bold));
			this->btSobelCuda->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btSobelCuda_Click);

			this->btInvertCuda->Location = System::Drawing::Point(980, 56);
			this->btInvertCuda->Size = System::Drawing::Size(140, 36);
			this->btInvertCuda->Text = L"Inversao (CUDA)";
			this->btInvertCuda->BackColor = System::Drawing::Color::FromArgb(77, 124, 15);
			this->btInvertCuda->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btInvertCuda->Font = (gcnew System::Drawing::Font(L"Segoe UI", 8.5f, System::Drawing::FontStyle::Bold));
			this->btInvertCuda->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btInvertCuda_Click);

			this->btMixedCuda->Location = System::Drawing::Point(1128, 56);
			this->btMixedCuda->Size = System::Drawing::Size(140, 36);
			this->btMixedCuda->Text = L"Misto Quad (CUDA)";
			this->btMixedCuda->BackColor = System::Drawing::Color::FromArgb(21, 128, 61);
			this->btMixedCuda->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btMixedCuda->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btMixedCuda_Click);

			// Linha 3: Controles de Video / Webcam em Tempo Real (Atividade Extra)
			this->btOpenVideo->Location = System::Drawing::Point(12, 102);
			this->btOpenVideo->Size = System::Drawing::Size(120, 32);
			this->btOpenVideo->Text = L"Abrir Video";
			this->btOpenVideo->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->btOpenVideo->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btOpenVideo->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btOpenVideo_Click);

			this->btWebcam->Location = System::Drawing::Point(138, 102);
			this->btWebcam->Size = System::Drawing::Size(115, 32);
			this->btWebcam->Text = L"Webcam";
			this->btWebcam->BackColor = System::Drawing::Color::FromArgb(3, 105, 161);
			this->btWebcam->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btWebcam->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btWebcam_Click);

			this->btDemoVideo->Location = System::Drawing::Point(259, 102);
			this->btDemoVideo->Size = System::Drawing::Size(120, 32);
			this->btDemoVideo->Text = L"Video Demo";
			this->btDemoVideo->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->btDemoVideo->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btDemoVideo->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btDemoVideo_Click);

			this->btStopVideo->Location = System::Drawing::Point(385, 102);
			this->btStopVideo->Size = System::Drawing::Size(105, 32);
			this->btStopVideo->Text = L"Parar Video";
			this->btStopVideo->BackColor = System::Drawing::Color::FromArgb(153, 27, 27);
			this->btStopVideo->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->btStopVideo->Enabled = false;
			this->btStopVideo->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::btStopVideo_Click);

			this->cmbVideoFilter->DropDownStyle = System::Windows::Forms::ComboBoxStyle::DropDownList;
			this->cmbVideoFilter->Location = System::Drawing::Point(502, 106);
			this->cmbVideoFilter->Size = System::Drawing::Size(185, 24);

			this->cmbVideoMode->DropDownStyle = System::Windows::Forms::ComboBoxStyle::DropDownList;
			this->cmbVideoMode->Location = System::Drawing::Point(695, 106);
			this->cmbVideoMode->Size = System::Drawing::Size(175, 24);

			this->lblVideoFps->Location = System::Drawing::Point(882, 108);
			this->lblVideoFps->Size = System::Drawing::Size(386, 22);
			this->lblVideoFps->Font = (gcnew System::Drawing::Font(L"Consolas", 10.0f, System::Drawing::FontStyle::Bold));
			this->lblVideoFps->ForeColor = System::Drawing::Color::FromArgb(56, 189, 248);
			this->lblVideoFps->Text = L"Video/Webcam: Inativo | FPS: --";

			// Titulos e 3 PictureBoxes lado a lado
			this->lblOrigTitle->Location = System::Drawing::Point(12, 146);
			this->lblOrigTitle->Size = System::Drawing::Size(300, 20);
			this->lblOrigTitle->Font = (gcnew System::Drawing::Font(L"Segoe UI", 9.5f, System::Drawing::FontStyle::Bold));
			this->lblOrigTitle->ForeColor = System::Drawing::Color::FromArgb(147, 197, 253);
			this->lblOrigTitle->Text = L"Imagem Original";

			this->lblCompTitle->Location = System::Drawing::Point(434, 146);
			this->lblCompTitle->Size = System::Drawing::Size(320, 20);
			this->lblCompTitle->Font = (gcnew System::Drawing::Font(L"Segoe UI", 9.5f, System::Drawing::FontStyle::Bold));
			this->lblCompTitle->ForeColor = System::Drawing::Color::FromArgb(196, 181, 253);
			this->lblCompTitle->Text = L"Comparacao (CPU / Multi-Thread)";

			this->bt_close_copy->Location = System::Drawing::Point(772, 143);
			this->bt_close_copy->Size = System::Drawing::Size(74, 24);
			this->bt_close_copy->Text = L"Limpar";
			this->bt_close_copy->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->bt_close_copy->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_close_copy->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_close_copy_Click);

			this->lblOutTitle->Location = System::Drawing::Point(856, 146);
			this->lblOutTitle->Size = System::Drawing::Size(320, 20);
			this->lblOutTitle->Font = (gcnew System::Drawing::Font(L"Segoe UI", 9.5f, System::Drawing::FontStyle::Bold));
			this->lblOutTitle->ForeColor = System::Drawing::Color::FromArgb(163, 230, 53);
			this->lblOutTitle->Text = L"Resultado (GPU CUDA / Filtro Ativo)";

			this->bt_close_output->Location = System::Drawing::Point(1194, 143);
			this->bt_close_output->Size = System::Drawing::Size(74, 24);
			this->bt_close_output->Text = L"Limpar";
			this->bt_close_output->BackColor = System::Drawing::Color::FromArgb(30, 41, 59);
			this->bt_close_output->FlatStyle = System::Windows::Forms::FlatStyle::Flat;
			this->bt_close_output->Click += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::bt_close_output_Click);

			this->pbox_input->Location = System::Drawing::Point(12, 170);
			this->pbox_input->Size = System::Drawing::Size(410, 320);
			this->pbox_input->BackColor = System::Drawing::Color::FromArgb(9, 13, 24);
			this->pbox_input->BorderStyle = System::Windows::Forms::BorderStyle::FixedSingle;
			this->pbox_input->SizeMode = System::Windows::Forms::PictureBoxSizeMode::Zoom;

			this->pbox_copy->Location = System::Drawing::Point(434, 170);
			this->pbox_copy->Size = System::Drawing::Size(412, 320);
			this->pbox_copy->BackColor = System::Drawing::Color::FromArgb(9, 13, 24);
			this->pbox_copy->BorderStyle = System::Windows::Forms::BorderStyle::FixedSingle;
			this->pbox_copy->SizeMode = System::Windows::Forms::PictureBoxSizeMode::Zoom;

			this->pbox_output->Location = System::Drawing::Point(856, 170);
			this->pbox_output->Size = System::Drawing::Size(412, 320);
			this->pbox_output->BackColor = System::Drawing::Color::FromArgb(9, 13, 24);
			this->pbox_output->BorderStyle = System::Windows::Forms::BorderStyle::FixedSingle;
			this->pbox_output->SizeMode = System::Windows::Forms::PictureBoxSizeMode::Zoom;

			// Painel de Temporizadores (em ms)
			this->lb_timer->Location = System::Drawing::Point(12, 502);
			this->lb_timer->Size = System::Drawing::Size(1256, 24);
			this->lb_timer->Font = (gcnew System::Drawing::Font(L"Consolas", 10.5f, System::Drawing::FontStyle::Bold));
			this->lb_timer->ForeColor = System::Drawing::Color::FromArgb(248, 250, 252);
			this->lb_timer->Text = L"Tempo de execucao: aguardando processamento...";

			this->lblCpuTime->Location = System::Drawing::Point(12, 530);
			this->lblCpuTime->Size = System::Drawing::Size(300, 24);
			this->lblCpuTime->Font = (gcnew System::Drawing::Font(L"Consolas", 10.0f, System::Drawing::FontStyle::Bold));
			this->lblCpuTime->ForeColor = System::Drawing::Color::FromArgb(148, 163, 184);
			this->lblCpuTime->Text = L"CPU Single-Thread: -- ms";

			this->lblMtTime->Location = System::Drawing::Point(325, 530);
			this->lblMtTime->Size = System::Drawing::Size(310, 24);
			this->lblMtTime->Font = (gcnew System::Drawing::Font(L"Consolas", 10.0f, System::Drawing::FontStyle::Bold));
			this->lblMtTime->ForeColor = System::Drawing::Color::FromArgb(192, 132, 252);
			this->lblMtTime->Text = L"CPU Multi-Thread: -- ms";

			this->lblCudaTime->Location = System::Drawing::Point(648, 530);
			this->lblCudaTime->Size = System::Drawing::Size(340, 24);
			this->lblCudaTime->Font = (gcnew System::Drawing::Font(L"Consolas", 10.0f, System::Drawing::FontStyle::Bold));
			this->lblCudaTime->ForeColor = System::Drawing::Color::FromArgb(163, 230, 53);
			this->lblCudaTime->Text = L"GPU CUDA: -- ms";

			this->lblSpeedup->Location = System::Drawing::Point(998, 530);
			this->lblSpeedup->Size = System::Drawing::Size(270, 24);
			this->lblSpeedup->Font = (gcnew System::Drawing::Font(L"Consolas", 10.0f, System::Drawing::FontStyle::Bold));
			this->lblSpeedup->ForeColor = System::Drawing::Color::FromArgb(56, 189, 248);
			this->lblSpeedup->Text = L"Speedup CUDA: -- x";

			// Tabela Comparativa (ListView)
			this->lvResults->Location = System::Drawing::Point(12, 562);
			this->lvResults->Size = System::Drawing::Size(1256, 186);
			this->lvResults->BackColor = System::Drawing::Color::FromArgb(22, 32, 51);
			this->lvResults->ForeColor = System::Drawing::Color::WhiteSmoke;
			this->lvResults->View = System::Windows::Forms::View::Details;
			this->lvResults->FullRowSelect = true;
			this->lvResults->GridLines = true;
			this->lvResults->Columns->Add(L"Filtro", 210);
			this->lvResults->Columns->Add(L"Resolucao", 120);
			this->lvResults->Columns->Add(L"CPU 1T (ms)", 135);
			this->lvResults->Columns->Add(L"CPU Multi-Thread (ms)", 175);
			this->lvResults->Columns->Add(L"CUDA Total (ms)", 155);
			this->lvResults->Columns->Add(L"CUDA Kernel (ms)", 155);
			this->lvResults->Columns->Add(L"Speedup MT", 145);
			this->lvResults->Columns->Add(L"Speedup CUDA", 145);

			// Timer de Video
			this->videoTimer->Interval = 15;
			this->videoTimer->Tick += gcnew System::EventHandler(this, &Pavic_gui_2024_Form::videoTimer_Tick);

			this->Controls->Add(this->bt_open);
			this->Controls->Add(this->btSaveOutput);
			this->Controls->Add(this->btHistogram);
			this->Controls->Add(this->cmbCompareFilter);
			this->Controls->Add(this->btCompareAll);
			this->Controls->Add(this->bt_close);
			this->Controls->Add(this->bt_exit);

			this->Controls->Add(this->bt_filter_bw);
			this->Controls->Add(this->bt_filter_Sepia);
			this->Controls->Add(this->bt_filter_Sepia_MultiThread);
			this->Controls->Add(this->btCuda);
			this->Controls->Add(this->btGaussianCuda);
			this->Controls->Add(this->btSobelCuda);
			this->Controls->Add(this->btInvertCuda);
			this->Controls->Add(this->btMixedCuda);

			this->Controls->Add(this->btOpenVideo);
			this->Controls->Add(this->btWebcam);
			this->Controls->Add(this->btDemoVideo);
			this->Controls->Add(this->btStopVideo);
			this->Controls->Add(this->cmbVideoFilter);
			this->Controls->Add(this->cmbVideoMode);
			this->Controls->Add(this->lblVideoFps);

			this->Controls->Add(this->lblOrigTitle);
			this->Controls->Add(this->lblCompTitle);
			this->Controls->Add(this->bt_close_copy);
			this->Controls->Add(this->lblOutTitle);
			this->Controls->Add(this->bt_close_output);
			this->Controls->Add(this->pbox_input);
			this->Controls->Add(this->pbox_copy);
			this->Controls->Add(this->pbox_output);

			this->Controls->Add(this->lb_timer);
			this->Controls->Add(this->lblCpuTime);
			this->Controls->Add(this->lblMtTime);
			this->Controls->Add(this->lblCudaTime);
			this->Controls->Add(this->lblSpeedup);
			this->Controls->Add(this->lvResults);

			(cli::safe_cast<System::ComponentModel::ISupportInitialize^>(this->pbox_input))->EndInit();
			(cli::safe_cast<System::ComponentModel::ISupportInitialize^>(this->pbox_copy))->EndInit();
			(cli::safe_cast<System::ComponentModel::ISupportInitialize^>(this->pbox_output))->EndInit();
			this->ResumeLayout(false);
		}
#pragma endregion

		void PopulateSelectors()
		{
			array<String^>^ filterNames = gcnew array<String^>{
				L"Sepia",
				L"Preto e Branco",
				L"Gaussian Blur 9x9",
				L"Deteccao de Bordas (Sobel)",
				L"Inversao de Cores",
				L"Filtro Misto (Quadrantes)"
			};
			cmbCompareFilter->Items->AddRange(filterNames);
			cmbCompareFilter->SelectedIndex = 0;

			cmbVideoFilter->Items->AddRange(filterNames);
			cmbVideoFilter->SelectedIndex = 2;

			cmbVideoMode->Items->Add(L"CPU Single-Thread");
			cmbVideoMode->Items->Add(L"CPU Multi-Thread");
			cmbVideoMode->Items->Add(L"GPU CUDA");
			cmbVideoMode->SelectedIndex = 2;
		}

		bool EnsureInputImage()
		{
			if (pbox_input->Image == nullptr) {
				MessageBox::Show(
					L"Por favor, abra uma imagem primeiro.",
					L"Nenhuma Imagem Carregada",
					MessageBoxButtons::OK,
					MessageBoxIcon::Warning
				);
				return false;
			}
			return true;
		}

		void SetPictureBoxBitmap(PictureBox^ box, Bitmap^ newBmp)
		{
			Image^ oldImg = box->Image;
			box->Image = newBmp;
			if (oldImg != nullptr && oldImg != pbox_input->Image && oldImg != newBmp) {
				delete oldImg;
			}
		}

		void RunSingleFilter(FilterKind filter, ProcessingMode mode, String^ label, PictureBox^ targetBox)
		{
			if (!EnsureInputImage()) return;

			Bitmap^ inputBmp = dynamic_cast<Bitmap^>(pbox_input->Image);
			if (inputBmp == nullptr) return;

			ProcessingResult res = processor->ProcessBitmap(inputBmp, filter, mode);
			if (!res.Success) {
				MessageBox::Show(
					L"Erro ao processar imagem: " + res.ErrorMessage,
					L"Erro de Processamento",
					MessageBoxButtons::OK,
					MessageBoxIcon::Error
				);
				return;
			}

			SetPictureBoxBitmap(targetBox, res.OutputBitmap);

			if (mode == ProcessingMode::CpuSingleThread) {
				lblCpuTime->Text = String::Format(L"CPU Single-Thread: {0:F2} ms", res.TotalMs);
				lb_timer->Text = String::Format(L"{0} (CPU 1 Thread): {1:F2} ms", label, res.TotalMs);
			}
			else if (mode == ProcessingMode::CpuMultiThread) {
				lblMtTime->Text = String::Format(L"CPU Multi-Thread ({0}T): {1:F2} ms", res.ThreadsUsed, res.TotalMs);
				lb_timer->Text = String::Format(L"{0} (CPU Multi-Thread {1}T): {2:F2} ms", label, res.ThreadsUsed, res.TotalMs);
			}
			else {
				lblCudaTime->Text = String::Format(L"GPU CUDA: {0:F2} ms (K: {1:F2} ms)", res.TotalMs, res.KernelMs);
				lb_timer->Text = String::Format(
					L"{0} (CUDA): Total {1:F2} ms | Kernel: {2:F2} ms | PCIe: {3:F2} ms",
					label, res.TotalMs, res.KernelMs, res.TransferMs
				);
			}
		}

		void StopVideoPlayback()
		{
			if (videoTimer != nullptr) {
				videoTimer->Stop();
			}
			if (processor != nullptr) {
				processor->CloseVideo();
			}
			videoRunning = false;
			if (btStopVideo != nullptr) btStopVideo->Enabled = false;
			if (lblVideoFps != nullptr) lblVideoFps->Text = L"Video/Webcam: Inativo | FPS: --";
		}

	private:
		System::Void Pavic_gui_2024_Form_Load(System::Object^ sender, System::EventArgs^ e)
		{
			processor->WarmupCuda();

			// Carrega imagem de exemplo automaticamente se disponivel
			String^ exeDir = Path::GetDirectoryName(Application::ExecutablePath);
			array<String^>^ candidates = gcnew array<String^>{
				Path::Combine(exeDir, L"images\\apple.jpg"),
				Path::Combine(Environment::CurrentDirectory, L"images\\apple.jpg"),
				Path::Combine(Environment::CurrentDirectory, L"pavic_gui_2024\\images\\apple.jpg")
			};
			for each (String^ path in candidates) {
				if (File::Exists(path)) {
					pbox_input->Image = gcnew Bitmap(path);
					break;
				}
			}
		}

		System::Void bt_open_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
			OpenFileDialog^ ofd = gcnew OpenFileDialog();
			ofd->Filter = L"Imagens (*.jpg;*.jpeg;*.png;*.bmp)|*.jpg;*.jpeg;*.png;*.bmp|Todos (*.*)|*.*";
			if (ofd->ShowDialog() == System::Windows::Forms::DialogResult::OK) {
				Bitmap^ loaded = gcnew Bitmap(ofd->FileName);
				Image^ old = pbox_input->Image;
				pbox_input->Image = loaded;
				if (old != nullptr) delete old;
			}
		}

		System::Void btSaveOutput_Click(System::Object^ sender, System::EventArgs^ e)
		{
			if (pbox_output->Image == nullptr) {
				MessageBox::Show(L"Nenhuma imagem processada para salvar.", L"Aviso", MessageBoxButtons::OK, MessageBoxIcon::Information);
				return;
			}
			SaveFileDialog^ sfd = gcnew SaveFileDialog();
			sfd->Filter = L"PNG (*.png)|*.png|JPEG (*.jpg)|*.jpg|BMP (*.bmp)|*.bmp";
			sfd->FileName = L"resultado_pavic_2026.png";
			if (sfd->ShowDialog() == System::Windows::Forms::DialogResult::OK) {
				pbox_output->Image->Save(sfd->FileName);
			}
		}

		System::Void btHistogram_Click(System::Object^ sender, System::EventArgs^ e)
		{
			if (!EnsureInputImage()) return;
			Bitmap^ inputBmp = dynamic_cast<Bitmap^>(pbox_input->Image);
			Bitmap^ hist = processor->GenerateHistogramImage(inputBmp);
			if (hist != nullptr) {
				SetPictureBoxBitmap(pbox_copy, hist);
				lb_timer->Text = L"Histograma RGB gerado em Comparacao.";
			}
		}

		System::Void bt_close_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
			Image^ oldIn = pbox_input->Image;
			pbox_input->Image = nullptr;
			SetPictureBoxBitmap(pbox_copy, nullptr);
			SetPictureBoxBitmap(pbox_output, nullptr);
			if (oldIn != nullptr) delete oldIn;
			lb_timer->Text = L"Tempo de execucao: aguardando processamento...";
		}

		System::Void bt_close_copy_Click(System::Object^ sender, System::EventArgs^ e)
		{
			SetPictureBoxBitmap(pbox_copy, nullptr);
		}

		System::Void bt_close_output_Click(System::Object^ sender, System::EventArgs^ e)
		{
			SetPictureBoxBitmap(pbox_output, nullptr);
		}

		System::Void bt_exit_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
			Application::Exit();
		}

		// Filtros Individuais
		System::Void bt_filter_bw_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::BlackAndWhite, ProcessingMode::CpuSingleThread, L"Preto e Branco", pbox_copy);
		}

		System::Void bt_filter_Sepia_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::Sepia, ProcessingMode::CpuSingleThread, L"Sepia", pbox_copy);
		}

		System::Void bt_filter_Sepia_MultiThread_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::Sepia, ProcessingMode::CpuMultiThread, L"Sepia", pbox_copy);
		}

		System::Void btCuda_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::Sepia, ProcessingMode::GpuCuda, L"Sepia", pbox_output);
		}

		System::Void btGaussianCuda_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::GaussianBlur, ProcessingMode::GpuCuda, L"Gaussian Blur 9x9", pbox_output);
		}

		System::Void btSobelCuda_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::SobelEdge, ProcessingMode::GpuCuda, L"Sobel Bordas", pbox_output);
		}

		System::Void btInvertCuda_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::Invert, ProcessingMode::GpuCuda, L"Inversao de Cores", pbox_output);
		}

		System::Void btMixedCuda_Click(System::Object^ sender, System::EventArgs^ e)
		{
			RunSingleFilter(FilterKind::MixedQuadrant, ProcessingMode::GpuCuda, L"Filtro Misto", pbox_output);
		}

		// Comparativo Lado a Lado: CPU 1T vs CPU Multi-Thread vs CUDA
		System::Void btCompareAll_Click(System::Object^ sender, System::EventArgs^ e)
		{
			if (!EnsureInputImage()) return;
			Bitmap^ inputBmp = dynamic_cast<Bitmap^>(pbox_input->Image);
			if (inputBmp == nullptr) return;

			FilterKind filter = static_cast<FilterKind>(cmbCompareFilter->SelectedIndex);
			String^ filterName = cmbCompareFilter->SelectedItem->ToString();

			ProcessingResult resCpu = processor->ProcessBitmap(inputBmp, filter, ProcessingMode::CpuSingleThread);
			ProcessingResult resMt = processor->ProcessBitmap(inputBmp, filter, ProcessingMode::CpuMultiThread);
			ProcessingResult resCuda = processor->ProcessBitmap(inputBmp, filter, ProcessingMode::GpuCuda);

			if (resCpu.OutputBitmap != nullptr) delete resCpu.OutputBitmap;

			if (!resCpu.Success || !resMt.Success || !resCuda.Success) {
				String^ msg = !resCuda.Success ? resCuda.ErrorMessage : L"Falha no comparativo.";
				MessageBox::Show(msg, L"Erro na Comparacao", MessageBoxButtons::OK, MessageBoxIcon::Error);
				if (resMt.OutputBitmap != nullptr) delete resMt.OutputBitmap;
				if (resCuda.OutputBitmap != nullptr) delete resCuda.OutputBitmap;
				return;
			}

			SetPictureBoxBitmap(pbox_copy, resMt.OutputBitmap);
			SetPictureBoxBitmap(pbox_output, resCuda.OutputBitmap);

			double speedupMt = (resMt.TotalMs > 0.001) ? (resCpu.TotalMs / resMt.TotalMs) : 1.0;
			double speedupCuda = (resCuda.TotalMs > 0.001) ? (resCpu.TotalMs / resCuda.TotalMs) : 1.0;

			lblCpuTime->Text = String::Format(L"CPU Single-Thread: {0:F2} ms", resCpu.TotalMs);
			lblMtTime->Text = String::Format(L"CPU Multi-Thread ({0}T): {1:F2} ms", resMt.ThreadsUsed, resMt.TotalMs);
			lblCudaTime->Text = String::Format(L"GPU CUDA: {0:F2} ms (K: {1:F2} ms)", resCuda.TotalMs, resCuda.KernelMs);
			lblSpeedup->Text = String::Format(L"Speedup CUDA: {0:F2}x (MT: {1:F2}x)", speedupCuda, speedupMt);
			lb_timer->Text = String::Format(
				L"Comparacao [{0}]: CPU 1T = {1:F2} ms  |  Multi-Thread = {2:F2} ms  |  CUDA = {3:F2} ms (Kernel {4:F2} ms)",
				filterName, resCpu.TotalMs, resMt.TotalMs, resCuda.TotalMs, resCuda.KernelMs
			);

			ListViewItem^ row = gcnew ListViewItem(filterName);
			row->SubItems->Add(String::Format(L"{0}x{1}", inputBmp->Width, inputBmp->Height));
			row->SubItems->Add(String::Format(L"{0:F2}", resCpu.TotalMs));
			row->SubItems->Add(String::Format(L"{0:F2}", resMt.TotalMs));
			row->SubItems->Add(String::Format(L"{0:F2}", resCuda.TotalMs));
			row->SubItems->Add(String::Format(L"{0:F2}", resCuda.KernelMs));
			row->SubItems->Add(String::Format(L"{0:F2}x", speedupMt));
			row->SubItems->Add(String::Format(L"{0:F2}x", speedupCuda));
			lvResults->Items->Insert(0, row);
		}

		// Atividade Extra: Video / Webcam em Tempo Real
		System::Void btOpenVideo_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
			OpenFileDialog^ ofd = gcnew OpenFileDialog();
			ofd->Filter = L"Videos (*.mp4;*.avi;*.wmv;*.mkv;*.mov)|*.mp4;*.avi;*.wmv;*.mkv;*.mov|Todos (*.*)|*.*";
			if (ofd->ShowDialog() == System::Windows::Forms::DialogResult::OK) {
				if (processor->OpenVideoFile(ofd->FileName)) {
					videoRunning = true;
					smoothedFps = 0.0;
					btStopVideo->Enabled = true;
					videoTimer->Start();
				} else {
					MessageBox::Show(processor->GetVideoError(), L"Erro ao Abrir Video", MessageBoxButtons::OK, MessageBoxIcon::Error);
				}
			}
		}

		System::Void btWebcam_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
			if (processor->OpenWebcam(0)) {
				videoRunning = true;
				smoothedFps = 0.0;
				btStopVideo->Enabled = true;
				videoTimer->Start();
			} else {
				MessageBox::Show(
					processor->GetVideoError() + L"\nIniciando Video Demo sintetico para teste de FPS.",
					L"Webcam Indisponivel",
					MessageBoxButtons::OK,
					MessageBoxIcon::Information
				);
				btDemoVideo_Click(sender, e);
			}
		}

		System::Void btDemoVideo_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
			if (processor->OpenSyntheticVideo(640, 480)) {
				videoRunning = true;
				smoothedFps = 0.0;
				btStopVideo->Enabled = true;
				videoTimer->Start();
			}
		}

		System::Void btStopVideo_Click(System::Object^ sender, System::EventArgs^ e)
		{
			StopVideoPlayback();
		}

		System::Void videoTimer_Tick(System::Object^ sender, System::EventArgs^ e)
		{
			if (!videoRunning) return;

			Bitmap^ frame = processor->ReadVideoFrame();
			if (frame == nullptr) return;

			FilterKind filter = static_cast<FilterKind>(cmbVideoFilter->SelectedIndex);
			ProcessingMode mode = static_cast<ProcessingMode>(cmbVideoMode->SelectedIndex);

			ProcessingResult res = processor->ProcessBitmap(frame, filter, mode);

			Image^ oldIn = pbox_input->Image;
			pbox_input->Image = frame;
			if (oldIn != nullptr) delete oldIn;

			if (res.Success && res.OutputBitmap != nullptr) {
				SetPictureBoxBitmap(pbox_output, res.OutputBitmap);
				double instFps = (res.TotalMs > 0.05) ? (1000.0 / res.TotalMs) : 999.0;
				smoothedFps = (smoothedFps <= 0.1) ? instFps : (0.8 * smoothedFps + 0.2 * instFps);
				lblVideoFps->Text = String::Format(
					L"FPS: {0:F1} | Frame: {1:F2} ms | {2}",
					smoothedFps, res.TotalMs, cmbVideoMode->SelectedItem->ToString()
				);
				lb_timer->Text = String::Format(
					L"Video Ao Vivo ({0} - {1}): {2:F2} ms ({3:F1} FPS)",
					cmbVideoFilter->SelectedItem->ToString(),
					cmbVideoMode->SelectedItem->ToString(),
					res.TotalMs,
					smoothedFps
				);
			}
		}
	};
}
