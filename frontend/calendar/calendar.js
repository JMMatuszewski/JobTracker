"use strict";
// This frame lives exactly as long as its Bokeh Div. No HTTP API access.
const doc = parent.Bokeh.documents[0];
const channel = doc.get_model_by_name(location.hash.slice(1));
const config = JSON.parse(channel.tags[0]);
const colors = {
  scheduled: "#17549c", "in progress": "#804600", completed: "#097053",
  rescheduled: "#7241a4", cancelled: "#ad3043", missed: "#566374"
};
for (const [status, color] of Object.entries(colors)) {
  const item = document.createElement("span");
  item.textContent = status;
  item.style.borderColor = color;
  document.getElementById("legend").append(item);
}
let sequence = 0;
function send(action) {
  channel.tags = [channel.tags[0], JSON.stringify({...action, sequence: ++sequence})];
}
function slot(start, end, allDay) {
  if (allDay) {
    start = luxon.DateTime.fromJSDate(start, {zone: config.zone}).set({hour: 9}).toJSDate();
    end = null;
  }
  send({type: "create", start: start.toISOString(),
        end: (end || new Date(+start + 3600000)).toISOString()});
}
function change(info) {
  const {id, start, end} = info.event;
  // Pessimistic update. Never leave an uncommitted time visible.
  info.revert();
  if (end) send({type: "times", id, start: start.toISOString(), end: end.toISOString()});
}
const calendar = new FullCalendar.Calendar(document.getElementById("calendar"), {
  timeZone: config.zone, initialDate: config.date, initialView: config.view,
  height: 610, firstDay: 1, nowIndicator: true, allDaySlot: false,
  editable: true, selectable: true, selectMinDistance: 5, eventResizableFromStart: true,
  dayMaxEvents: true, eventDisplay: "block", scrollTime: "08:00:00",
  headerToolbar: {left: "prev,next today", center: "title", right: "dayGridMonth,timeGridWeek,timeGridDay"},
  events: config.events.map(e => ({...e, color: colors[e.status]})),
  eventClassNames: ({event}) => event.id === config.selected ? ["current-event"] : [],
  eventClick: ({event}) => send({type: "edit", id: event.id}),
  dateClick: info => slot(info.date, null, info.allDay),
  select: info => slot(info.start, info.end, info.allDay),
  eventDrop: change, eventResize: change,
  eventDidMount({el,event}) {
    el.dataset.testid = "event-" + event.id;
    el.title = event.title + " (" + event.extendedProps.status + ")";
    el.setAttribute("aria-label", el.title);
    if (event.id === config.selected) el.setAttribute("aria-current","true");
  },
  datesSet({view}) {
    for (const name of ["prev","next","today","dayGridMonth","timeGridWeek","timeGridDay"]) {
      const button = document.querySelector(".fc-" + name + "-button");
      if (button) button.dataset.testid = "calendar-" + name;
    }
    send({type: "navigate", view: view.type, date: calendar.getDate().toISOString()});
  }
});
calendar.render();
window.addEventListener("pagehide", () => calendar.destroy(), {once: true});
