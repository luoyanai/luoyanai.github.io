% 准备绘制曲线的数据点。
% 取得ankle_a及ankle_v数据的转置，以保证这些数据是列向量。
params = [va.ankle_a(:) va.ankle_v(:)]';

% 使用cscvn创建三次样条曲线
cv = cscvn(params);

% 新建一个图形窗口
figure;

% 使用fnplt函数绘制Bezier曲线，适当调整曲线的分辨率
fnplt(cv, 2, 0.001); % 递减最后一个参数可增加绘制曲线的平滑度

% 绘制原始数据点以便比较
hold on;
plot(va.ankle_a, va.ankle_v, 'o', 'MarkerFaceColor', 'r', 'MarkerSize', 4);

% 设置图形的样式
xlabel('Ankle a (units)');
ylabel('Ankle v (units)');
title('Smooth Ankle v Versus Ankle a');
legend({'Smooth Curve', 'Original Data'}, 'Location', 'best');
grid on;
