#!/bin/sh

xrdb merge ~/.Xresources 
# xbacklight -set 10 &
# feh --bg-fill ~/Pictures/wall/gruv.png 
xset r rate 200 50 &
picom &
variety &
copyq &
flameshot &
# optimus-manager-qt &
blueman-applet &
nm-applet &
volumeicon &
/usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1 &
# xfce4-power-manager &
# sh ~/Téléchargements/OpenFreezeCenter/at_startup.sh &
/usr/lib/xfce4/notifyd/xfce4-notifyd &

# Mouse section
ID=$(xinput list --id-only pointer:"Corsair Corsair Gaming SCIMITAR PRO RGB Mouse")
xinput set-prop $ID "libinput Scroll Method Enabled" 0, 0, 1
xinput set-prop $ID "libinput Button Scrolling Button" 2

~/.config/chadwm/scripts/screen.sh &

~/.config/chadwm/scripts/bar.sh &
while type dwm >/dev/null; do dwm && continue || break; done
