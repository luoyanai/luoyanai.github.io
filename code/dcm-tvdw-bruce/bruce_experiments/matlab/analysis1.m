% 用于绘图的数据（根据您提供的示例）
timeWithVHS = suc.time;
timeWithoutVHS = failed.time;
comWithVHS = suc.body_z; % Success是您的数据结构体
comWithoutVHS = failed.body_z; % failed是您的数据结构体
ankleWithVHS = suc.ankle_r_z; % 您的数据结构体中有关VHS的ankle数据
ankleWithoutVHS = failed.ankle_l_z; % 您的数据结构体中未使用VHS的ankle数据

% 创建图形并绘制COM数据
figure;
mainAx = gca; % 获取当前坐标轴的句柄
yyaxis(mainAx, 'left'); % 激活左侧的Y轴


xlim([0 10]);
plot(mainAx, timeWithVHS, comWithVHS, 'LineWidth', 3.5, 'DisplayName', 'Com With NBCTD', 'Color', [0.4, 0.4, 0.4]); % 使用VHS的数据，并用蓝色表示。
hold on;
plot(mainAx, timeWithoutVHS, comWithoutVHS, 'LineStyle', '--', 'LineWidth', 2.5, 'DisplayName', 'Com With N-Step+DCM', 'Color', [240/255, 147/255, 0/255]); % 未使用VHS的数据，并用灰色表示。
plot(mainAx, timeWithoutVHS(end), comWithoutVHS(end), 'X', 'MarkerSize', 16, 'LineWidth', 2, 'Color', 'k', 'DisplayName', 'Failure Point'); % 在最后一个点用黑色的"X”标记。
ylim([0.55 0.665]); 
% 设置左侧Y轴的标签和标题
xlabel(mainAx, 'Time (s)', 'FontSize', 24);
ylabel(mainAx, 'COM Height (m)', 'FontSize', 24);
grid(mainAx, 'on'); % 关闭网格线
set(mainAx, 'FontSize', 18); % 设置主轴的字体大小
% 设置字体大小和右侧Y轴颜色
set(mainAx, 'FontSize', 18);
set(mainAx, 'YColor', 'k'); % 设置右侧Y轴的颜色为黑色以保持一致性

% 激活右侧的Y轴并绘制ankle数据
yyaxis(mainAx, 'right');
xlim([0 10]);
ylim([0.185 0.35]); % 此处假定右侧Y轴的范围不变
plot(mainAx, timeWithVHS, ankleWithVHS, 'LineStyle', '-', 'LineWidth', 3.5, 'DisplayName', 'Ankle With NBCTD', 'Color', [0.9373, 0.3059, 0.3059]); % 使用VHS的ankle数据，并用红橙色表示。
plot(mainAx, timeWithoutVHS, ankleWithoutVHS, 'LineStyle', '--', 'LineWidth', 2.5, 'DisplayName', 'Ankle With N-Step+DCM', 'Color', [12/255, 127/255, 194/255]); % 未使用VHS的ankle数据，并用金色表示。
plot(mainAx, timeWithoutVHS(end), ankleWithoutVHS(end), 'X', 'MarkerSize', 16, 'LineWidth', 2, 'Color', 'k', 'HandleVisibility', 'off'); % 不显示在图例中
ylabel(mainAx, 'Ankle position (m)', 'FontSize', 24);



% 设置字体大小和右侧Y轴颜色
set(mainAx, 'FontSize', 24);
set(mainAx, 'YColor', 'k'); % 设置右侧Y轴的颜色为黑色以保持一致性

% 添加图例
legend(mainAx, 'show', 'Location', 'best');
set(mainAx.Legend, 'FontSize', 24);



% 改进网格线，增加透明度以便不至于太突出，但又能辅助阅读数据
grid(mainAx, 'on'); % Switches the grid on
set(mainAx, 'GridLineStyle', '--'); % Set to a dashed line style
set(mainAx, 'GridAlpha', 0.3); % Set the transparency of the grid lines
set(mainAx, 'GridColor', [0.1, 0.1, 0.1]); % Set color of the grid lines



set(gcf, 'Color', [1 1 1]); % 设置当前图形对象的背景色为白色



% Box the plot for a tighter and more professional presentation
box(mainAx, 'on');

% 如果GUI允许，考虑使用质感填充或类似的视觉效果使图表更富吸引力


