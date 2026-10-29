/** Move only this action's own focus before a busy/error control disappears.
 * No later network or image completion is allowed to take focus back.
 */
export function focusGuideSurface(button:HTMLElement):boolean{
 if(button.ownerDocument.activeElement!==button)return false;
 const surface=button.closest<HTMLElement>('[data-guide-workspace]');
 if(!surface)return false;surface.focus({preventScroll:true});return true;
}
