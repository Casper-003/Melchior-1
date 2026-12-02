#include <stdio.h>

int main()
{
    double lr = 0.01;//学习率
    //目标曲线：y = x ^ 2.
    double y[9] = {1.0, 0.5625, 0.25, 0.0625, 0.0,0.0625,0.25,0.5625,1.0};//数组x,y是训练数据集
    double x[9] = {-1,-0.75,-0.5,-0.25,0,0.25,0.5,0.75,1};
    double w1[6] = {-0.8,-0.4,-0.3,0.2,0.5,0.9};//六段直线的斜率。这个斜率的推荐范围是怎么确定的？
    double b1[6] = {-0.35,-0.29,0,0.125,0.285,-0.097};//六段直线的截距。同上，这个截距的推荐范围又是怎么确定的？我不按推荐走会影响修正吗？
    double z;//中间变量z，用于计算直线的函数值。
    double h[6];//参与后续计算的，除去负值的z，即正半轴的z值
    double y_pred[9];//预测值
    double b2 = 0.1;//初始外层截距
    double w2[6] = {0.4, -0.3, 0.5, -0.4, 0.3, 0.5};//直线的权重
    for(int epoch = 0;epoch < 20000;epoch++)//epoch为训练次数
    {
        for(int i = 0;i < 9;i++)
        {
            y_pred[i] = b2; 
            for (int j = 0; j < 6; j++)
            {
                z = w1[j] * x[i]+b1[j];
                h[j] = z > 0 ? z : 0;
                y_pred[i] += w2[j] * h[j];
            }
            double err = y_pred[i] - y[i];
            b2 -= err * lr ;
            for(int j = 0; j < 6; j++)
            {
                b1[j] -= err * lr;
            }

            if(epoch%2000 == 0)
            {
                printf("x = %.4f，y = %.4f，本次y_pred = %.4f\n",x[i],y[i],y_pred[i]);
            }
        }



    }
    return 0;
}