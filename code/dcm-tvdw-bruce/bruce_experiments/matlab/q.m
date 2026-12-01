% 用于绘图的数据（根据您提供的示例）
timeWithVHS = suc.time;
timeWithoutVHS = failed.time;
comWithVHS = suc.body_z; % Success是您的数据结构体
comWithoutVHS = failed.body_z; % failed是您的数据结构体
ankleWithVHS = suc.ankle_l_z; % 您的数据结构体中有关VHS的ankle数据
ankleWithoutVHS = failed.ankle_l_z; % 您的数据结构体中未使用VHS的ankle数据

% 创建图形并绘制COM数据
figure('Color', [1 1 1]); % 设置图背景为白色
mainAx = gca; % 获取当前坐标轴的句柄
yyaxis(mainAx, 'left'); % 激活左侧的Y轴
xlim([-0.5 10.5]);
ylim([0.55 0.65]); 

% 绘制COM数据，选取深红色和深灰色
plot(mainAx, timeWithVHS, comWithVHS, 'LineWidth', 3, 'DisplayName', 'COM With VHS', 'Color', [0.6350, 0.0780, 0.1840]); % 深红色表示使用VHS
hold on;
plot(mainAx, timeWithoutVHS, comWithoutVHS, 'LineStyle', '--', 'LineWidth', 2.5, 'DisplayName', 'COM Without VHS', 'Color', [0.41, 0.41, 0.41]); % 深灰色表示未使用VHS
plot(mainAx, timeWithoutVHS(end), comWithoutVHS(end), 'X', 'MarkerSize', 12, 'LineWidth', 3, 'Color', 'k', 'DisplayName', 'COM Failure Point'); % 在最后一个点用黑色的“X”标记

% 设置左侧Y轴的标签和标题
xlabel(mainAx, 'Time (s)', 'FontSize', 14, 'FontWeight', 'bold');
ylabel(mainAx, 'COM position (units)', 'FontSize', 14, 'FontWeight', 'bold');
title(mainAx, 'Comparison of COM and Ankle Position With and Without VHS', 'FontSize', 16, 'FontWeight', 'bold');
set(mainAx, 'FontSize', 12, 'FontName', 'Arial');

grid(mainAx, 'on'); % 打开网格线

% 激活右侧的Y轴并绘制ankle数据
yyaxis(mainAx, 'right');
ylim([0.185 0.35]); % 此处假定右侧Y轴的范围不变

% 绘制Ankle数据，选取不同的红色调和灰色调相近的颜色
plot(mainAx, timeWithVHS, ankleWithVHS, 'LineStyle', '-', 'LineWidth', 3, 'DisplayName', 'Ankle With VHS', 'Color', [0.8500, 0.3250, 0.0980]); % 红橙色表示使用VHS
plot(mainAx, timeWithoutVHS, ankleWithoutVHS, 'LineStyle', '--', 'LineWidth', 2.5, 'DisplayName', 'Ankle Without VHS', 'Color', [0.59, 0.59, 0.59]); % 浅灰色表示未使用VHS
ylabel(mainAx, 'Ankle position (units)', 'FontSize', 14, 'FontWeight', 'bold');

% 设置右侧Y轴颜色和字体
set(mainAx, 'FontSize', 12, 'FontName', 'Arial');
set(mainAx.YAxis(2), 'Color', 'k'); % 设置右侧Y轴标签的颜色为黑色

% 设置图例并调整其位置和字体
legend(mainAx, 'Show', 'Location', 'northwest'); % 将图例放置在图的左上角
set(mainAx.Legend, 'FontSize', 10, 'FontName', 'Arial', 'TextColor', 'black', 'Box', 'off'); % 设置无边框以增强美观

% 对图形进行美化
box(mainAx, 'off'); % 移除图表边框

% 最终显示图表
hold off;
