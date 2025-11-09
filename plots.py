import matplotlib.pyplot as plt
import numpy as np


def plot_simulation_results(fig, axes, canvas, stats, params):
    for ax in axes:
        ax.clear()
    ax1, ax2, ax3 = axes

    if not stats['customers_served'] > 0:
        ax1.text(0.5, 0.5, 'Немає даних для відображення', horizontalalignment='center',
                 verticalalignment='center', transform=ax1.transAxes)
        canvas.draw()
        return

    ax1.plot(range(len(stats['queue_lengths_over_time'])), stats['queue_lengths_over_time'], label='Черга до кас',
             color='crimson')
    ax1.axhline(y=params['max_queue_tolerance'], color='orange', linestyle=':',
                label=f"Поріг ({params['max_queue_tolerance']} людей)")
    ax1.set_ylabel('К-ть клієнтів')
    ax1.set_title('Динаміка черги до кас')
    ax1.legend()
    ax1.axhline(np.mean(stats['queue_lengths_over_time']), color='gray', linestyle='--',
                label=f"Сер: {np.mean(stats['queue_lengths_over_time']):.2f}")

    ax2.plot(range(len(stats['kiosk_utilization'])), stats['kiosk_utilization'], label='Завантаженість кас (%)',
             color='darkblue')
    ax2.set_ylabel('% Завантаж.')
    ax2.set_title('Динаміка завантаженості кас')
    ax2.legend()
    ax2.axhline(np.mean(stats['kiosk_utilization']), color='gray', linestyle='--',
                label=f"Сер: {np.mean(stats['kiosk_utilization']):.2f}%")

    ax3.plot(range(len(stats['kitchen_queue_lengths_over_time'])), stats['kitchen_queue_lengths_over_time'],
             label='Черга на збірку', color='darkgreen')
    ax3.set_ylabel('К-ть замовлень')
    ax3.set_title('Динаміка черги на кухні')
    ax3.legend()
    ax3.axhline(np.mean(stats['kitchen_queue_lengths_over_time']), color='gray', linestyle='--',
                label=f"Сер: {np.mean(stats['kitchen_queue_lengths_over_time']):.2f}")

    SIM_TIME = params['sim_duration_hours'] * 60
    START_TIME_HOUR = params['start_time_hour']
    hours = range(0, SIM_TIME + 60, 60 * 2)
    hour_labels = [f"{(START_TIME_HOUR + h // 60) % 24:02d}:00" for h in hours]
    ax3.set_xlabel('Час роботи')
    plt.setp(ax3, xticks=hours, xticklabels=hour_labels)
    plt.setp(ax3.get_xticklabels(), rotation=45, ha="right")

    fig.suptitle('Аналіз роботи закладу', fontsize=16)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    canvas.draw()