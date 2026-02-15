
# i18n.py - Internationalization for Dividend Bot

STRINGS = {
    'en': {
        'start_welcome': "🐝 **Dividend Swarm Bot v2.0**\nOnline and monitoring your empire.\n\nChoose an action from the menu below:",
        'cmd_status': "📊 `/status` - Portfolio Status",
        'cmd_hunger': "🔋 `/hunger` - Dividend Reinvestment Needs",
        'cmd_alerts': "🚨 `/alerts` - Portfolio Risk Audit",
        'cmd_snowball': "❄️ `/snowball` - Financial Goal Projection",
        'cmd_project': "🧙 `/project [years]` - Growth Simulation",
        'cmd_recession': "🔥 `/recession [on/off]` - Dividend Stress Test",
        'cmd_glossary': "📚 `/glossary` - Financial Terms Dictionary",
        'cmd_charts': "🎨 `/charts` - Visual Intelligence",
        'cmd_calendar': "📅 `/calendar` - Upcoming Ex-Dates and Payments",
        'cmd_payout': "💰 `/payout [amount]` - Stocks needed to pay a cost",
        'cmd_rebalance': "⚖️ `/rebalance` - Strategic Rebalancing Assistant",
        'cmd_freedom': "🕊️ `/freedom` - Financial Freedom Counter",
        'cmd_language': "🌍 `/language` - Change language / Cambiar idioma",
        'msg_syncing': "🔄 **Syncing with the Hive...**",
        'msg_error_data': "❌ Error retrieving portfolio data.",
        'msg_calendar_agenda': "📅 **Consulting Agenda...**",
        'msg_calendar_no_events': "🤷‍♂️ **No events in sight**\nNo upcoming confirmed Ex-Dates or Payments.",
        'msg_calendar_title': "📅 **Dividend Calendar**\n\n",
        'msg_calendar_footer': "_Showing the next 10 events._",
        'msg_rebalance_calc': "⚖️ **Calculating rebalancing strategy...**",
        'msg_lang_selected': "✅ Language changed to English.",
        'msg_lang_choose': "Please choose your preferred language:",
        'msg_lang_btn_en': "English 🇺🇸",
        'msg_lang_btn_es': "Español 🇪🇸",
    },
    'es': {
        'start_welcome': "🐝 **Dividend Swarm Bot v2.0**\nOnline y monitoreando tu imperio.\n\nElige una acción del menú:",
        'cmd_status': "📊 `/status` - Estado de la Cartera",
        'cmd_hunger': "🔋 `/hunger` - Necesidad de Reinversión",
        'cmd_alerts': "🚨 `/alerts` - Auditoría de Riesgos",
        'cmd_snowball': "❄️ `/snowball` - Proyección de Metas",
        'cmd_project': "🧙 `/project [años]` - Simulación de Crecimiento",
        'cmd_recession': "🔥 `/recession [on/off]` - Test de Estrés",
        'cmd_glossary': "📚 `/glossary` - Glosario Financiero",
        'cmd_charts': "🎨 `/charts` - Inteligencia Visual",
        'cmd_calendar': "📅 `/calendar` - Próximas Fechas y Pagos",
        'cmd_payout': "💰 `/payout [importe]` - Acciones necesarias para pagar un gasto",
        'cmd_rebalance': "⚖️ `/rebalance` - Asistente de Rebalanceo",
        'cmd_freedom': "🕊️ `/freedom` - Contador de Libertad",
        'cmd_language': "🌍 `/language` - Change language / Cambiar idioma",
        'msg_syncing': "🔄 **Sincronizando con la Colmena...**",
        'msg_error_data': "❌ Error obteniendo datos de cartera.",
        'msg_calendar_agenda': "📅 **Consultando Agenda...**",
        'msg_calendar_no_events': "🤷‍♂️ **Sin eventos a la vista**\nNo hay Ex-Dates ni Pagos confirmados próximamente.",
        'msg_calendar_title': "📅 **Calendario de Dividendos**\n\n",
        'msg_calendar_footer': "_Mostrando los próximos 10 eventos._",
        'msg_rebalance_calc': "⚖️ **Calculando estrategia de rebalanceo...**",
        'msg_lang_selected': "✅ Idioma cambiado a Español.",
        'msg_lang_choose': "Por favor elige tu idioma preferido:",
        'msg_lang_btn_en': "English 🇺🇸",
        'msg_lang_btn_es': "Español 🇪🇸",
    }
}

def get_text(key, lang='en'):
    """Returns the translated string for a given key and language."""
    return STRINGS.get(lang, STRINGS['en']).get(key, STRINGS['en'].get(key, key))
