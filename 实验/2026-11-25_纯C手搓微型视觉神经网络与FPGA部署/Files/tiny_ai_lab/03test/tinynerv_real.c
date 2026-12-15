#include <stdio.h>
#include <math.h>
#include <stdlib.h>

#define TRAIN_N 3823
#define TEST_N  1797
#define IN_DIM  64
#define HIDDEN  16
#define OUT_DIM 10

// 放到 main() 外面当全局变量，避开 Windows 1~2 MB 默认栈溢出闪退
static double X_train[TRAIN_N][IN_DIM];
static int    Y_train[TRAIN_N];
static double X_test[TEST_N][IN_DIM];
static int    Y_test[TEST_N];

// 最大值函数：用于 Softmax 减去最大值防 exp() 溢出
double find_max(const double arr[], int n)
{
	double max = arr[0];
	for (int i = 1; i < n; i++)
	{
		if (arr[i] > max)
		{
			max = arr[i];
		}
	}
	return max;
}

// 找最大值下标：挑出概率最高的数字 (0~9)
int find_argmax(const double arr[], int n)
{
	int best = 0;
	for (int i = 1; i < n; i++)
	{
		if (arr[i] > arr[best])
		{
			best = i;
		}
	}
	return best;
}

// 读取 UCI optdigits 纯文本数据集（每行 64 个 0~16 像素 + 1 个 0~9 标签）
// 读入时顺手除以 16.0 归一化到 [0.0, 1.0]
int load_optdigits(const char *path, double X[][IN_DIM], int Y[], int max_n)
{
	FILE *fp = fopen(path, "r");
	if (!fp)
	{
		printf("错误：无法打开数据文件 %s\n", path);
		return -1;
	}

	int count = 0;
	while (count < max_n)
	{
		int ok = 1;
		for (int pixel = 0; pixel < IN_DIM; pixel++)
		{
			int val = 0;
			if (fscanf(fp, "%d,", &val) != 1)
			{
				ok = 0;
				break;
			}
			X[count][pixel] = val / 16.0; // 归一化到 0.0 ~ 1.0
		}
		if (!ok)
		{
			break;
		}
		if (fscanf(fp, "%d", &Y[count]) != 1)
		{
			break;
		}
		count++;
	}

	fclose(fp);
	return count;
}

int main(void)
{
	int n_train = load_optdigits("data/optdigits.tra", X_train, Y_train, TRAIN_N);
	int n_test  = load_optdigits("data/optdigits.tes", X_test,  Y_test,  TEST_N);
	if (n_train <= 0 || n_test <= 0)
	{
		return 1;
	}
	printf("数据加载完成：训练集 %d 张，官方测试集 %d 张\n", n_train, n_test);

	// 神经网络参数（与 tinynerv.c 一致：64 -> 16 -> 10，共 1,210 个参数）
	double w1[HIDDEN][IN_DIM], w2[OUT_DIM][HIDDEN];
	double b1[HIDDEN] = {0};
	double b2[OUT_DIM] = {0};
	double z[HIDDEN], h[HIDDEN];
	double score[OUT_DIM], p[OUT_DIM];
	double err[OUT_DIM], err_h[HIDDEN];

	double lr = 0.01;
	int epochs = 50;

	// 随机初始化权重到 [-0.25, +0.25]（打破对称性，量级稍小更利于大样本稳定收敛）
	srand(42);
	for (int nerv = 0; nerv < HIDDEN; nerv++)
	{
		for (int pixel = 0; pixel < IN_DIM; pixel++)
		{
			w1[nerv][pixel] = (((double)rand() / RAND_MAX) - 0.5) * 0.5;
		}
	}
	for (int num = 0; num < OUT_DIM; num++)
	{
		for (int nerv = 0; nerv < HIDDEN; nerv++)
		{
			w2[num][nerv] = (((double)rand() / RAND_MAX) - 0.5) * 0.5;
		}
	}

	// ==================== 1. 训练阶段（核心算法沿用 tinynerv.c） ====================
	for (int epoch = 0; epoch < epochs; epoch++)
	{
		int train_correct = 0;

		for (int img = 0; img < n_train; img++)
		{
			// 前向第 1 层：64 像素 -> 16 隐藏神经元 + ReLU
			for (int nerv = 0; nerv < HIDDEN; nerv++)
			{
				z[nerv] = b1[nerv];
				for (int pixel = 0; pixel < IN_DIM; pixel++)
				{
					z[nerv] += w1[nerv][pixel] * X_train[img][pixel];
				}
				h[nerv] = z[nerv] > 0 ? z[nerv] : 0;
			}

			// 前向第 2 层：16 隐藏神经元 -> 10 数字打分
			for (int num = 0; num < OUT_DIM; num++)
			{
				score[num] = b2[num];
				for (int nerv = 0; nerv < HIDDEN; nerv++)
				{
					score[num] += w2[num][nerv] * h[nerv];
				}
			}

			// Softmax 概率化
			double max_s = find_max(score, OUT_DIM);
			double sigma = 0;
			for (int i = 0; i < OUT_DIM; i++)
			{
				sigma += exp(score[i] - max_s);
			}
			for (int i = 0; i < OUT_DIM; i++)
			{
				p[i] = exp(score[i] - max_s) / sigma;
			}

			if (find_argmax(p, OUT_DIM) == Y_train[img])
			{
				train_correct++;
			}

			// 终点误差 err = p - target
			for (int num = 0; num < OUT_DIM; num++)
			{
				double t = (num == Y_train[img]) ? 1.0 : 0.0;
				err[num] = p[num] - t;
			}

			// 用旧 w2 汇总误差到中间层
			for (int nerv = 0; nerv < HIDDEN; nerv++)
			{
				err_h[nerv] = 0;
				for (int k = 0; k < OUT_DIM; k++)
				{
					err_h[nerv] += err[k] * w2[k][nerv];
				}
			}

			// 更新第 2 层
			for (int num = 0; num < OUT_DIM; num++)
			{
				for (int nerv = 0; nerv < HIDDEN; nerv++)
				{
					w2[num][nerv] -= lr * h[nerv] * err[num];
				}
				b2[num] -= lr * err[num];
			}

			// 更新第 1 层（带 ReLU 门锁）
			for (int nerv = 0; nerv < HIDDEN; nerv++)
			{
				if (h[nerv] > 0)
				{
					for (int pixel = 0; pixel < IN_DIM; pixel++)
					{
						w1[nerv][pixel] -= lr * err_h[nerv] * X_train[img][pixel];
					}
					b1[nerv] -= lr * err_h[nerv];
				}
			}
		}

		if (epoch == 0 || (epoch + 1) % 10 == 0)
		{
			printf("第 %2d 轮 | 训练集准确率：%d / %d (%.2f%%)\n",
			       epoch + 1, train_correct, n_train, 100.0 * train_correct / n_train);
		}
	}

	// ==================== 2. 官方 1,797 张未见真手写图盲测 ====================
	int test_correct = 0;
	for (int img = 0; img < n_test; img++)
	{
		for (int nerv = 0; nerv < HIDDEN; nerv++)
		{
			z[nerv] = b1[nerv];
			for (int pixel = 0; pixel < IN_DIM; pixel++)
			{
				z[nerv] += w1[nerv][pixel] * X_test[img][pixel];
			}
			h[nerv] = z[nerv] > 0 ? z[nerv] : 0;
		}
		for (int num = 0; num < OUT_DIM; num++)
		{
			score[num] = b2[num];
			for (int nerv = 0; nerv < HIDDEN; nerv++)
			{
				score[num] += w2[num][nerv] * h[nerv];
			}
		}
		if (find_argmax(score, OUT_DIM) == Y_test[img])
		{
			test_correct++;
		}
	}

	printf("\n===== 官方 1,797 张全新真实手写数字盲测结果 =====\n");
	printf("命中：%d / %d (%.2f%%)\n",
	       test_correct, n_test, 100.0 * test_correct / n_test);

	return 0;
}
