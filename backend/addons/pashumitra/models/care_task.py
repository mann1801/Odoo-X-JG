from odoo import fields, models


class CareTask(models.Model):
    _name = 'pashu.care.task'
    _description = 'Boarding Care Task'
    _order = 'due_at, id'

    name = fields.Char('Task', required=True)
    boarding_id = fields.Many2one('pashu.boarding', 'Stay', required=True, index=True, ondelete='cascade')
    pet_id = fields.Many2one(related='boarding_id.pet_id')
    kennel_id = fields.Many2one(related='boarding_id.kennel_id')
    due_at = fields.Datetime('Due', required=True, index=True)
    kind = fields.Selection([
        ('meal', 'Meal'), ('medication', 'Medication'), ('walk', 'Walk'), ('photo', 'Photo'),
    ], required=True)
    done_at = fields.Datetime('Done', readonly=True)
    done_by_id = fields.Many2one('res.users', 'Done By', index='btree_not_null', ondelete='set null', readonly=True)
    photo = fields.Image(max_width=1920, max_height=1920)

    _once = models.Constraint('UNIQUE (boarding_id, due_at, kind)', "This task is already on the checklist.")

    def action_done(self):
        self.filtered(lambda task: not task.done_at).write({
            'done_at': fields.Datetime.now(),
            'done_by_id': self.env.uid,
        })

    def action_undo(self):
        self.write({'done_at': False, 'done_by_id': False})

    def mark_done(self, done=True):
        """API: tick or untick a care task. Returns who did it and when."""
        self.ensure_one()
        if done:
            self.action_done()
        else:
            self.action_undo()
        return {
            'id': self.id,
            'done_at': fields.Datetime.to_string(self.done_at) if self.done_at else False,
            'done_by': self.done_by_id.sudo().name,
            'stay_progress': round(self.boarding_id.task_progress),
        }
